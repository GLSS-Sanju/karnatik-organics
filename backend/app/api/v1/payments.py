"""Razorpay payment endpoints: create order, verify signature, webhook, and admin refund."""

from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    AdminPrincipal,
    get_current_customer,
    require_csrf,
    require_permission,
    write_audit_log,
)
from app.core.database import get_db, utcnow
from app.models.order import Order, OrderStatusHistory, Payment
from app.models.user import User
from app.services.notification_service import notify_customer_order_update
from app.services.razorpay_service import (
    compute_payment_signature,
    create_razorpay_order,
    refund_razorpay_payment,
    verify_payment_signature,
    verify_webhook_signature,
)

router = APIRouter(tags=["payments-razorpay"])


class RazorpayCreateOrderIn(BaseModel):
    order_number: str = Field(min_length=3, max_length=40)


class RazorpayVerifyIn(BaseModel):
    order_number: str = Field(min_length=3, max_length=40)
    razorpay_order_id: str = Field(min_length=4, max_length=100)
    razorpay_payment_id: str = Field(min_length=4, max_length=100)
    razorpay_signature: str = Field(min_length=8, max_length=255)


class RazorpayRefundIn(BaseModel):
    reason: str = Field(default="Refunded by administrator", max_length=255)


@router.post("/payments/razorpay/create-order", dependencies=[Depends(require_csrf)])
def razorpay_create_order_endpoint(
    payload: RazorpayCreateOrderIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    """Create a Razorpay payment order for an existing unpaid customer order."""
    order = db.execute(
        select(Order).where(
            Order.order_number == payload.order_number.strip(),
            Order.user_id == customer.id,
        )
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cancelled order cannot be paid.")
    if order.payment_status == "paid":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This order is already paid. Duplicate payment blocked.",
        )

    # Return existing pending Razorpay order idempotently (protects against double-click on Pay)
    if order.razorpay_order_id:
        from app.services.razorpay_service import _effective_secrets, amount_inr_to_paise

        try:
            key_id, _secret, _wh, is_mock = _effective_secrets()
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        result = {
            "order_number": order.order_number,
            "razorpay_order_id": order.razorpay_order_id,
            "amount_paise": amount_inr_to_paise(Decimal(order.total_inr)),
            "currency": "INR",
            "key_id": key_id,
            "mock_mode": is_mock,
            "status": "created",
        }
        return result

    try:
        rzp = create_razorpay_order(
            order_number=order.order_number,
            amount_inr=Decimal(order.total_inr),
            notes={"order_number": order.order_number},
        )
    except RuntimeError as exc:
        msg = str(exc)
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if "not configured" in msg.lower()
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=msg) from exc

    order.razorpay_order_id = rzp["razorpay_order_id"]
    order.updated_at = utcnow()
    db.commit()
    return {"order_number": order.order_number, **rzp}


@router.post("/payments/razorpay/mock-signature", dependencies=[Depends(require_csrf)])
def razorpay_mock_signature_helper(
    payload: RazorpayCreateOrderIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    """Dev/test-only helper to produce a valid mock signature when explicitly enabled."""
    from app.core.config import get_settings
    from app.services.razorpay_service import _effective_secrets

    settings = get_settings()
    if not settings.mock_payments_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Mock payment helper is disabled.",
        )
    _k, _s, _wh, is_mock = _effective_secrets()
    if not is_mock:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Mock payment helper is disabled when live Razorpay keys are configured.",
        )
    order = db.execute(
        select(Order).where(
            Order.order_number == payload.order_number.strip(),
            Order.user_id == customer.id,
        )
    ).scalar_one_or_none()
    if not order or not order.razorpay_order_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Razorpay order not found.")
    pay_id = f"pay_mock_{uuid.uuid4().hex[:14]}"
    sig = compute_payment_signature(order.razorpay_order_id, pay_id)
    return {
        "razorpay_order_id": order.razorpay_order_id,
        "razorpay_payment_id": pay_id,
        "razorpay_signature": sig,
        "mock_mode": True,
    }


def _mark_order_paid_idempotent(
    db: Session,
    order: Order,
    *,
    razorpay_payment_id: str,
    razorpay_signature: Optional[str] = None,
    source: str = "razorpay_verify",
) -> bool:
    """Atomically mark order + payment paid exactly once. Returns False if already paid."""
    if order.payment_status == "paid":
        return False
    now = utcnow()
    order.payment_status = "paid"
    order.razorpay_payment_id = razorpay_payment_id
    if razorpay_signature:
        order.razorpay_signature = razorpay_signature
    if order.status == "order_placed":
        order.status = "order_confirmed"
        order.confirmed_at = order.confirmed_at or now
        order.tracking_stage = "Order Confirmed"
    order.updated_at = now

    payments = db.execute(select(Payment).where(Payment.order_id == order.id)).scalars().all()
    if payments:
        for p in payments:
            p.status = "paid"
            p.method = "gateway"
            p.reference_id = razorpay_payment_id
            p.verified_at = now
            p.updated_at = now
    else:
        db.add(
            Payment(
                order_id=order.id,
                method="gateway",
                amount_inr=Decimal(order.total_inr),
                status="paid",
                reference_id=razorpay_payment_id,
                verified_at=now,
            )
        )

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=order.status,
            note=f"Razorpay payment verified ({razorpay_payment_id}, via {source})",
            location="Online Payment",
        )
    )
    notify_customer_order_update(
        db,
        order,
        stage_label="Payment Confirmed",
        note=f"Payment {razorpay_payment_id} verified. Your order is confirmed!",
        location="Online Payment",
        expected_delivery_date=order.expected_delivery_date,
    )
    return True


@router.post("/payments/razorpay/verify", dependencies=[Depends(require_csrf)])
def razorpay_verify_payment(
    payload: RazorpayVerifyIn,
    request: Request,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    """Verify Razorpay HMAC-SHA256 payment signature server-side with double-pay protection."""
    order = db.execute(
        select(Order)
        .where(
            Order.order_number == payload.order_number.strip(),
            Order.user_id == customer.id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order is cancelled.")
    if order.razorpay_order_id and order.razorpay_order_id != payload.razorpay_order_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Razorpay order ID mismatch.",
        )

    if order.payment_status == "paid":
        return {
            "verified": True,
            "idempotent_replay": True,
            "order_number": order.order_number,
            "payment_status": order.payment_status,
            "razorpay_payment_id": order.razorpay_payment_id,
        }

    if not verify_payment_signature(
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
    ):
        order.payment_status = "failed"
        for p in db.execute(select(Payment).where(Payment.order_id == order.id)).scalars():
            p.status = "failed"
        write_audit_log(
            db,
            action="payment.razorpay_signature_failed",
            resource_type="order",
            resource_id=str(order.id),
            actor_user_id=customer.id,
            details={"order_number": order.order_number},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay payment signature.",
        )

    order.razorpay_order_id = order.razorpay_order_id or payload.razorpay_order_id
    _mark_order_paid_idempotent(
        db,
        order,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
        source="razorpay_verify",
    )
    write_audit_log(
        db,
        action="payment.razorpay_verified",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=customer.id,
        details={"order_number": order.order_number, "payment_id": payload.razorpay_payment_id},
        request=request,
    )
    db.commit()
    return {
        "verified": True,
        "idempotent_replay": False,
        "order_number": order.order_number,
        "payment_status": order.payment_status,
        "razorpay_payment_id": order.razorpay_payment_id,
    }


@router.post("/payments/razorpay/webhook")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(default=None, alias="X-Razorpay-Signature"),
    db: Session = Depends(get_db),
) -> dict:
    """Verified Razorpay webhook handler (payment.captured, payment.failed, refund.processed)."""
    raw_body = await request.body()
    if not verify_webhook_signature(raw_body, x_razorpay_signature or ""):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay webhook signature.",
        )

    try:
        event_data = json.loads(raw_body.decode("utf-8"))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload.") from exc

    event_name = str(event_data.get("event") or "")
    pay_entity = (event_data.get("payload") or {}).get("payment", {}).get("entity", {})
    rzp_order_id = pay_entity.get("order_id")
    rzp_payment_id = pay_entity.get("id")

    if not rzp_order_id:
        return {"ok": True, "ignored": True, "event": event_name}

    order = db.execute(
        select(Order).where(Order.razorpay_order_id == rzp_order_id).with_for_update()
    ).scalar_one_or_none()
    if not order:
        return {"ok": True, "order_found": False, "event": event_name}

    if event_name == "payment.captured" and rzp_payment_id:
        changed = _mark_order_paid_idempotent(
            db, order, razorpay_payment_id=rzp_payment_id, source="razorpay_webhook"
        )
        db.commit()
        return {"ok": True, "event": event_name, "updated": changed}

    if event_name == "payment.failed":
        if order.payment_status != "paid":
            order.payment_status = "failed"
            for p in db.execute(select(Payment).where(Payment.order_id == order.id)).scalars():
                p.status = "failed"
            db.commit()
        return {"ok": True, "event": event_name}

    if event_name == "refund.processed":
        order.payment_status = "refunded"
        for p in db.execute(select(Payment).where(Payment.order_id == order.id)).scalars():
            p.status = "refunded"
        db.commit()
        return {"ok": True, "event": event_name}

    return {"ok": True, "ignored": True, "event": event_name}


@router.post("/admin/orders/{order_id}/refund", dependencies=[Depends(require_csrf)])
def admin_refund_order(
    order_id: uuid.UUID,
    payload: RazorpayRefundIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> dict:
    """Refund a paid order via Razorpay (or safe mock when keys are empty)."""
    order = db.execute(select(Order).where(Order.id == order_id).with_for_update()).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.payment_status == "refunded":
        return {
            "refunded": True,
            "idempotent_replay": True,
            "order_number": order.order_number,
            "refund_id": order.razorpay_refund_id,
        }
    if order.payment_status != "paid":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only paid orders can be refunded.",
        )

    pay_id = order.razorpay_payment_id or f"pay_mock_{order.order_number}"
    try:
        rfnd = refund_razorpay_payment(
            razorpay_payment_id=pay_id,
            amount_inr=Decimal(order.total_inr),
            reason=payload.reason,
        )
    except RuntimeError as exc:
        msg = str(exc)
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if "not configured" in msg.lower()
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=msg) from exc

    now = utcnow()
    order.payment_status = "refunded"
    order.razorpay_refund_id = rfnd["refund_id"]
    order.updated_at = now
    for p in db.execute(select(Payment).where(Payment.order_id == order.id)).scalars():
        p.status = "refunded"
        p.updated_at = now

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=order.status,
            note=f"Refund issued ({rfnd['refund_id']}): {payload.reason}",
            location="Payment Refund",
            changed_by_user_id=principal.user.id,
        )
    )
    write_audit_log(
        db,
        action="order.refunded",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"order_number": order.order_number, "refund_id": rfnd["refund_id"], "mock_mode": rfnd["mock_mode"]},
        request=request,
    )
    db.commit()
    return {
        "refunded": True,
        "idempotent_replay": False,
        "order_number": order.order_number,
        "refund_id": rfnd["refund_id"],
        "mock_mode": rfnd["mock_mode"],
    }

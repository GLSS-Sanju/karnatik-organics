"""Admin order management, status transitions, Flipkart/Amazon Delivery OTP & payment verification."""

import hmac
import math
import re
import uuid
from datetime import timedelta
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.api.v1.orders import serialize_order_detail
from app.core.database import get_db, utcnow
from app.core.security import hash_lookup_key
from app.models.order import Order, OrderItem, OrderStatusHistory, Payment
from app.models.user import AdminUser, User
from app.schemas.order import (
    AdminOrderStatusUpdateIn,
    AdminPaymentUpdateIn,
    DeliveryAgentOut,
    DeliveryAssignIn,
    DeliveryOtpVerifyIn,
    OrderDetailOut,
    OrderSummaryOut,
)
from app.services.notification_service import assign_order_delivery_otp, notify_customer_order_update
from app.services.order_service import ALLOWED_ADMIN_TRANSITIONS, cancel_order_transaction
from app.services.report_service import order_to_summary

_DEFAULT_TRACKING_STAGE = {
    "order_confirmed": ("Order Confirmed", "Karnatik Organics Studio"),
    "processing": ("Packing", "Karnatik Organics Studio — Shivamogga"),
    "shipped": ("Shipped", "In Transit"),
    "out_for_delivery": ("Near Your Location / Out for Delivery", "Local Delivery Hub"),
    "delivered": ("Delivered", "Delivered to Customer"),
    "cancelled": ("Cancelled", "Order Cancelled"),
}

router = APIRouter(prefix="/admin/orders", tags=["admin-orders"])


@router.get("", response_model=List[OrderSummaryOut])
def admin_list_orders(
    response: Response,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    _principal: AdminPrincipal = Depends(require_permission("orders.read")),
    db: Session = Depends(get_db),
) -> List[OrderSummaryOut]:
    """List orders with SQL pagination & indexed order_number/email lookup (100k-scale safe)."""
    filters = []
    if status_filter:
        filters.append(Order.status == status_filter)

    if search and search.strip():
        raw = search.strip()
        if "@" in raw:
            email_digest = hash_lookup_key(raw.lower(), purpose="email")
            sub_users = select(User.id).where(User.email_hash == email_digest)
            filters.append(Order.user_id.in_(sub_users))
        else:
            escaped = (
                raw.upper()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            filters.append(Order.order_number.ilike(f"%{escaped}%", escape="\\"))

    count_stmt = select(func.count(Order.id))
    stmt = select(Order).order_by(Order.created_at.desc(), Order.id.asc())
    if filters:
        count_stmt = count_stmt.where(*filters)
        stmt = stmt.where(*filters)

    total_count = int(db.execute(count_stmt).scalar() or 0)
    total_pages = max(1, math.ceil(total_count / page_size)) if total_count > 0 else 1
    offset = (page - 1) * page_size
    orders = db.execute(stmt.offset(offset).limit(page_size)).scalars().all()

    response.headers["X-Total-Count"] = str(total_count)
    response.headers["X-Page"] = str(page)
    response.headers["X-Page-Size"] = str(page_size)
    response.headers["X-Total-Pages"] = str(total_pages)

    if not orders:
        return []
    counts: Dict[uuid.UUID, int] = {
        oid: int(qty)
        for oid, qty in db.execute(
            select(OrderItem.order_id, func.coalesce(func.sum(OrderItem.quantity), 0))
            .where(OrderItem.order_id.in_([o.id for o in orders]))
            .group_by(OrderItem.order_id)
        )
    }
    return [order_to_summary(o, counts.get(o.id, 0), include_customer_otp=False) for o in orders]


@router.get("/reconciliation")
def admin_orders_reconciliation(
    _principal: AdminPrincipal = Depends(require_permission("orders.read")),
    db: Session = Depends(get_db),
) -> dict:
    """Read-only payment/order consistency check (catches double payments or missing records)."""
    orders = db.execute(select(Order).order_by(Order.created_at.desc())).scalars().all()
    payments = db.execute(select(Payment)).scalars().all()
    payments_by_order: Dict[uuid.UUID, List[Payment]] = {}
    order_ids = {o.id for o in orders}
    for p in payments:
        payments_by_order.setdefault(p.order_id, []).append(p)

    paid_orders_no_paid_payment = []
    multiple_paid_payments = []
    paid_payment_on_bad_order = []
    active_orders_no_payment = []

    for o in orders:
        o_pays = payments_by_order.get(o.id, [])
        paid_pays = [p for p in o_pays if p.status == "paid"]
        if len(paid_pays) > 1:
            multiple_paid_payments.append(
                {"order_number": o.order_number, "paid_payment_count": len(paid_pays)}
            )
        if o.payment_status == "paid" and len(paid_pays) == 0:
            paid_orders_no_paid_payment.append(
                {"order_number": o.order_number, "status": o.status}
            )
        if len(paid_pays) > 0 and (o.status == "cancelled" or o.payment_status != "paid"):
            paid_payment_on_bad_order.append(
                {"order_number": o.order_number, "status": o.status, "payment_status": o.payment_status}
            )
        if o.status != "cancelled" and len(o_pays) == 0:
            active_orders_no_payment.append(
                {"order_number": o.order_number, "status": o.status}
            )

    orphan_payments = [str(p.id) for p in payments if p.order_id not in order_ids]
    healthy = not any(
        (
            paid_orders_no_paid_payment,
            multiple_paid_payments,
            paid_payment_on_bad_order,
            active_orders_no_payment,
            orphan_payments,
        )
    )
    return {
        "healthy": healthy,
        "checked_orders": len(orders),
        "checked_payments": len(payments),
        "paid_orders_without_paid_payment": paid_orders_no_paid_payment,
        "orders_with_multiple_paid_payments": multiple_paid_payments,
        "paid_payments_on_unpaid_or_cancelled_orders": paid_payment_on_bad_order,
        "active_orders_without_payment": active_orders_no_payment,
        "orphan_payment_count": len(orphan_payments),
    }


@router.get("/delivery-agents", response_model=List[DeliveryAgentOut])
def admin_list_delivery_agents(
    _principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> List[DeliveryAgentOut]:
    """List active staff/admin accounts eligible to be assigned as a Delivery Person."""
    rows = (
        db.execute(
            select(AdminUser)
            .options(joinedload(AdminUser.user), joinedload(AdminUser.role))
            .order_by(AdminUser.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )
    return [
        DeliveryAgentOut(
            id=row.user.id,
            display_name=row.display_name,
            username=row.username,
            role=row.role.name if row.role else "order_staff",
        )
        for row in rows
        if row.user and row.user.is_active
    ]


@router.get("/{order_id}", response_model=OrderDetailOut)
def admin_get_order(
    order_id: uuid.UUID,
    _principal: AdminPrincipal = Depends(require_permission("orders.read")),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    order = (
        db.execute(
            select(Order)
            .options(
                joinedload(Order.items),
                joinedload(Order.payments),
                joinedload(Order.status_history),
            )
            .where(Order.id == order_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    # Never expose customer's secret Delivery OTP in admin/delivery JSON
    return serialize_order_detail(order, include_customer_otp=False)


def _complete_order_delivery(
    db: Session,
    order: Order,
    *,
    otp: Optional[str],
    override_reason: Optional[str],
    note: Optional[str],
    stage_label: str,
    loc_label: str,
    principal: AdminPrincipal,
    request: Request,
) -> None:
    """Enforce Customer 6-digit Delivery OTP or Super-Admin emergency override before marking Delivered."""
    now = utcnow()
    cleaned_otp = re.sub(r"\s+", "", otp or "")
    has_override = "delivery.otp_override" in principal.permissions

    if cleaned_otp:
        if not order.delivery_otp_hash:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No Delivery OTP has been generated for this order yet. Ask Super Admin to generate one.",
            )
        if order.delivery_otp_attempts >= 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Delivery OTP locked after 5 failed attempts. Ask Super Admin to generate a new OTP.",
            )
        candidate_digest = hash_lookup_key(cleaned_otp, purpose="delivery_otp")
        if not hmac.compare_digest(candidate_digest, order.delivery_otp_hash):
            order.delivery_otp_attempts += 1
            order.updated_at = now
            write_audit_log(
                db,
                action="order.delivery_otp_failed",
                resource_type="order",
                resource_id=str(order.id),
                actor_user_id=principal.user.id,
                actor_role=principal.role_name,
                details={"order_number": order.order_number, "attempts": order.delivery_otp_attempts},
                request=request,
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Incorrect Customer Delivery OTP (attempt {order.delivery_otp_attempts} of 5).",
            )
        order.delivery_otp_verified_at = now
        order.delivery_otp_encrypted = None
        order.delivery_otp_attempts = 0
    elif has_override:
        order.delivery_override_reason = (override_reason or note or "Super Admin direct completion")[:255]
        order.delivery_otp_encrypted = None
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer 6-digit Delivery OTP is required. Ask the customer for their Delivery OTP to mark Delivered.",
        )

    order.status = "delivered"
    order.tracking_stage = stage_label
    order.tracking_location = loc_label
    order.delivered_at = now
    if order.payment_method == "cod":
        order.payment_status = "paid"
        for p in db.execute(select(Payment).where(Payment.order_id == order.id)).scalars():
            p.status = "paid"
            p.verified_by_admin_id = principal.user.id
            p.verified_at = now
    order.updated_at = now

    hist_note = note or (
        "Delivered & Customer Delivery OTP verified"
        if cleaned_otp
        else f"Delivered via Super Admin override ({order.delivery_override_reason})"
    )
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="delivered",
            note=hist_note,
            location=loc_label,
            changed_by_user_id=principal.user.id,
        )
    )
    notify_customer_order_update(
        db,
        order,
        stage_label=stage_label,
        note=hist_note,
        location=loc_label,
        expected_delivery_date=order.expected_delivery_date,
    )
    write_audit_log(
        db,
        action="order.delivered_verified" if cleaned_otp else "order.delivered_super_override",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={
            "order_number": order.order_number,
            "otp_verified": bool(cleaned_otp),
            "override_reason": order.delivery_override_reason,
        },
        request=request,
    )
    db.commit()


@router.patch(
    "/{order_id}/status",
    response_model=OrderDetailOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_order_status(
    order_id: uuid.UUID,
    payload: AdminOrderStatusUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Validate and apply an order fulfillment status transition with audit trail."""
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    prev_status = order.status
    allowed = ALLOWED_ADMIN_TRANSITIONS.get(prev_status, [])
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition order from '{prev_status}' to '{payload.status}'.",
        )

    if payload.status == "cancelled":
        cancel_order_transaction(
            db,
            order,
            reason=payload.note or "Cancelled by administrator",
            actor_user_id=principal.user.id,
            is_admin=True,
        )
        notify_customer_order_update(
            db,
            order,
            stage_label="Cancelled",
            note=payload.note or "Order cancelled by administrator.",
            location="Order Cancelled",
            expected_delivery_date=None,
        )
        write_audit_log(
            db,
            action="order.cancelled",
            resource_type="order",
            resource_id=str(order.id),
            actor_user_id=principal.user.id,
            actor_role=principal.role_name,
            details={"order_number": order.order_number, "previous": prev_status, "note": payload.note},
            request=request,
        )
        db.commit()
    else:
        now = utcnow()
        default_stage, default_loc = _DEFAULT_TRACKING_STAGE.get(
            payload.status, (payload.status.replace("_", " ").title(), "In Progress")
        )
        stage_label = payload.tracking_stage or default_stage
        loc_label = payload.tracking_location or default_loc

        if payload.status == "delivered":
            _complete_order_delivery(
                db,
                order,
                otp=payload.delivery_otp,
                override_reason=payload.override_reason,
                note=payload.note,
                stage_label=stage_label,
                loc_label=loc_label,
                principal=principal,
                request=request,
            )
            return admin_get_order(order_id, principal, db)

        order.status = payload.status
        order.tracking_stage = stage_label
        order.tracking_location = loc_label
        if payload.expected_delivery_date is not None:
            order.expected_delivery_date = payload.expected_delivery_date
        elif payload.status == "order_confirmed" and order.expected_delivery_date is None:
            order.expected_delivery_date = now + timedelta(days=5)

        if payload.status == "order_confirmed" and order.confirmed_at is None:
            order.confirmed_at = now
        if payload.status in ("shipped", "out_for_delivery") and not order.delivery_otp_hash:
            assign_order_delivery_otp(db, order, notify_customer=True)

        order.updated_at = now
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                status=payload.status,
                note=payload.note or f"Updated to {stage_label}",
                location=loc_label,
                changed_by_user_id=principal.user.id,
            )
        )
        notify_customer_order_update(
            db,
            order,
            stage_label=stage_label,
            note=payload.note,
            location=loc_label,
            expected_delivery_date=order.expected_delivery_date,
        )
        write_audit_log(
            db,
            action="order.status_updated",
            resource_type="order",
            resource_id=str(order.id),
            actor_user_id=principal.user.id,
            actor_role=principal.role_name,
            details={
                "order_number": order.order_number,
                "previous": prev_status,
                "new": payload.status,
                "tracking_stage": stage_label,
                "tracking_location": loc_label,
            },
            request=request,
        )
        db.commit()

    return admin_get_order(order_id, principal, db)


@router.patch(
    "/{order_id}/payment",
    response_model=OrderDetailOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_payment_status(
    order_id: uuid.UUID,
    payload: AdminPaymentUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Server-side payment verification update by authorized administrator."""
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    now = utcnow()
    prev = order.payment_status
    if payload.payment_status == "paid":
        if order.status == "cancelled":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot mark a cancelled order as paid.",
            )
        if prev == "paid":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order is already marked paid. Double payment prevented.",
            )
    order.payment_status = payload.payment_status
    order.updated_at = now

    for p in db.execute(select(Payment).where(Payment.order_id == order.id)).scalars():
        p.status = payload.payment_status
        if payload.reference_id:
            p.reference_id = payload.reference_id
        if payload.payment_status == "paid":
            p.verified_by_admin_id = principal.user.id
            p.verified_at = now
        p.updated_at = now

    write_audit_log(
        db,
        action="order.payment_updated",
        resource_type="payment",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={
            "order_number": order.order_number,
            "previous": prev,
            "new": payload.payment_status,
        },
        request=request,
    )
    db.commit()
    return admin_get_order(order_id, principal, db)


@router.patch(
    "/{order_id}/assign-delivery",
    response_model=OrderDetailOut,
    dependencies=[Depends(require_csrf)],
)
def admin_assign_delivery_person(
    order_id: uuid.UUID,
    payload: DeliveryAssignIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Assign a Delivery Person / Staff account to an order and optionally issue Delivery OTP."""
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if payload.delivery_user_id is not None:
        agent = db.execute(
            select(User).where(
                User.id == payload.delivery_user_id,
                User.user_type == "admin",
                User.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if not agent:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery person not found or inactive.")
    order.assigned_delivery_user_id = payload.delivery_user_id
    should_auto_otp = (
        (payload.delivery_user_id is not None or payload.generate_otp)
        and order.status not in ("delivered", "cancelled")
        and not order.delivery_otp_hash
    )
    if should_auto_otp:
        assign_order_delivery_otp(db, order, notify_customer=True)
    order.updated_at = utcnow()
    write_audit_log(
        db,
        action="order.delivery_assigned",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"delivery_user_id": str(payload.delivery_user_id) if payload.delivery_user_id else None},
        request=request,
    )
    db.commit()
    return admin_get_order(order_id, principal, db)


@router.post(
    "/{order_id}/generate-delivery-otp",
    response_model=OrderDetailOut,
    dependencies=[Depends(require_csrf)],
)
def super_admin_generate_delivery_otp(
    order_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("delivery.otp_override")),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Super-Admin-only endpoint to generate or reset the Customer 6-digit Delivery OTP."""
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status in ("delivered", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot generate Delivery OTP when order is already {order.status}.",
        )
    assign_order_delivery_otp(db, order, notify_customer=True)
    order.updated_at = utcnow()
    write_audit_log(
        db,
        action="order.delivery_otp_generated",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"order_number": order.order_number},
        request=request,
    )
    db.commit()
    return admin_get_order(order_id, principal, db)


@router.post(
    "/{order_id}/verify-delivery-otp",
    response_model=OrderDetailOut,
    dependencies=[Depends(require_csrf)],
)
def delivery_verify_otp_and_complete(
    order_id: uuid.UUID,
    payload: DeliveryOtpVerifyIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Delivery Person / Admin enters Customer's 6-digit Delivery OTP to complete delivery."""
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cancelled order cannot be delivered.")
    if order.status == "delivered":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order is already delivered.")
    if order.status not in ALLOWED_ADMIN_TRANSITIONS or "delivered" not in ALLOWED_ADMIN_TRANSITIONS.get(
        order.status, []
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order must be shipped/out_for_delivery before Delivery OTP completion (current: {order.status}).",
        )
    _complete_order_delivery(
        db,
        order,
        otp=payload.otp,
        override_reason=None,
        note=payload.note,
        stage_label="Delivered",
        loc_label=payload.location or "Delivered to Customer",
        principal=principal,
        request=request,
    )
    return admin_get_order(order_id, principal, db)

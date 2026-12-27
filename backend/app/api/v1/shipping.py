"""Shiprocket shipping endpoints: create shipment, AWB, tracking, cancel, and webhook."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import (
    AdminPrincipal,
    _resolve_active_session,
    require_csrf,
    require_permission,
    write_audit_log,
)
from app.core.database import get_db, utcnow
from app.core.security import ADMIN_SESSION_COOKIE, CUSTOMER_SESSION_COOKIE
from app.models.order import Order, OrderStatusHistory
from app.services.notification_service import notify_customer_order_update
from app.services.shiprocket_service import (
    assign_shiprocket_awb,
    cancel_shiprocket_order,
    create_shiprocket_order,
    track_shiprocket_awb,
    verify_shiprocket_webhook_token,
)

router = APIRouter(tags=["shipping-shiprocket"])


@router.post("/admin/orders/{order_id}/shiprocket/create", dependencies=[Depends(require_csrf)])
def admin_create_shiprocket_shipment(
    order_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> dict:
    """Create a Shiprocket order & shipment (mocked safely when credentials are blank)."""
    order = (
        db.execute(select(Order).options(joinedload(Order.items)).where(Order.id == order_id))
        .unique()
        .scalar_one_or_none()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot ship a cancelled order.")
    if order.shiprocket_shipment_id:
        return {
            "idempotent_replay": True,
            "shiprocket_order_id": order.shiprocket_order_id,
            "shiprocket_shipment_id": order.shiprocket_shipment_id,
            "status": order.shiprocket_tracking_status or "NEW",
        }

    addr = order.shipping_address_snapshot or {}
    sr_items = [
        {
            "name": i.product_name_snapshot[:60],
            "sku": str(i.product_id)[:20],
            "units": int(i.quantity),
            "selling_price": float(i.unit_price_inr),
        }
        for i in order.items
    ]
    total_weight_kg = sum((i.weight_grams_snapshot * i.quantity) for i in order.items) / 1000.0
    try:
        res = create_shiprocket_order(
            order_number=order.order_number,
            created_date=order.created_at.strftime("%Y-%m-%d %H:%M"),
            billing_name=str(addr.get("recipient_name") or order.customer_name_snapshot),
            billing_address=str(addr.get("address_line1") or "Karnataka"),
            billing_city=str(addr.get("city") or "Shivamogga"),
            billing_pincode=str(addr.get("postal_code") or "577204"),
            billing_state=str(addr.get("state") or "Karnataka"),
            billing_email=str(order.customer_email_snapshot),
            billing_phone=str(addr.get("mobile_number") or order.customer_mobile_snapshot),
            payment_method=order.payment_method,
            subtotal_inr=float(order.total_inr),
            items=sr_items,
            total_weight_kg=total_weight_kg or 0.5,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    order.shiprocket_order_id = res["shiprocket_order_id"]
    order.shiprocket_shipment_id = res["shiprocket_shipment_id"]
    order.shiprocket_tracking_status = res["status"]
    order.updated_at = utcnow()
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=order.status,
            note=f"Shiprocket shipment created ({res['shiprocket_shipment_id']})",
            location="Dispatch",
            changed_by_user_id=principal.user.id,
        )
    )
    write_audit_log(
        db,
        action="shipping.shiprocket_created",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details=res,
        request=request,
    )
    db.commit()
    return {"idempotent_replay": False, **res}


@router.post("/admin/orders/{order_id}/shiprocket/awb", dependencies=[Depends(require_csrf)])
def admin_generate_shiprocket_awb(
    order_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> dict:
    """Assign courier AWB code to an existing Shiprocket shipment."""
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if not order.shiprocket_shipment_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Create a Shiprocket shipment before generating an AWB.",
        )
    if order.shiprocket_awb_code:
        return {
            "idempotent_replay": True,
            "awb_code": order.shiprocket_awb_code,
            "courier_name": order.shiprocket_courier_name,
            "tracking_url": order.shiprocket_tracking_url,
            "status": order.shiprocket_tracking_status or "AWB Assigned",
        }

    try:
        res = assign_shiprocket_awb(order.shiprocket_shipment_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    order.shiprocket_awb_code = res["awb_code"]
    order.shiprocket_courier_name = res["courier_name"]
    order.shiprocket_tracking_url = res["tracking_url"]
    order.shiprocket_tracking_status = res["status"]
    order.updated_at = utcnow()
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=order.status,
            note=f"AWB assigned: {res['awb_code']} ({res['courier_name']})",
            location="Dispatch",
            changed_by_user_id=principal.user.id,
        )
    )
    notify_customer_order_update(
        db,
        order,
        stage_label="Courier Assigned",
        note=f"AWB {res['awb_code']} assigned via {res['courier_name']}.",
        location="Dispatch",
        expected_delivery_date=order.expected_delivery_date,
    )
    write_audit_log(
        db,
        action="shipping.shiprocket_awb_assigned",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details=res,
        request=request,
    )
    db.commit()
    return {"idempotent_replay": False, **res}


@router.get("/orders/{order_number}/shiprocket/track")
def track_order_shiprocket(
    order_number: str,
    db: Session = Depends(get_db),
    cust_token: Optional[str] = Cookie(default=None, alias=CUSTOMER_SESSION_COOKIE),
    adm_token: Optional[str] = Cookie(default=None, alias=ADMIN_SESSION_COOKIE),
) -> dict:
    """Return Shiprocket tracking info for the owning customer or an authenticated admin."""
    cust_sess = _resolve_active_session(db, cust_token, "customer")
    adm_sess = _resolve_active_session(db, adm_token, "admin")
    if not cust_sess and not adm_sess:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    order = db.execute(
        select(Order).where(Order.order_number == order_number.strip())
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if not adm_sess and cust_sess and order.user_id != cust_sess.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if not order.shiprocket_awb_code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No AWB tracking number assigned to this order yet.",
        )

    try:
        res = track_shiprocket_awb(order.shiprocket_awb_code)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    order.shiprocket_tracking_status = res["current_status"]
    order.updated_at = utcnow()
    db.commit()
    return res


@router.post("/admin/orders/{order_id}/shiprocket/cancel", dependencies=[Depends(require_csrf)])
def admin_cancel_shiprocket_shipment(
    order_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("orders.update")),
    db: Session = Depends(get_db),
) -> dict:
    """Cancel an existing Shiprocket shipment."""
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if not order.shiprocket_order_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No Shiprocket order exists for this order.",
        )

    try:
        res = cancel_shiprocket_order(order.shiprocket_order_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    order.shiprocket_tracking_status = "Cancelled"
    order.updated_at = utcnow()
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status=order.status,
            note=f"Shiprocket shipment cancelled ({order.shiprocket_order_id})",
            location="Dispatch",
            changed_by_user_id=principal.user.id,
        )
    )
    write_audit_log(
        db,
        action="shipping.shiprocket_cancelled",
        resource_type="order",
        resource_id=str(order.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details=res,
        request=request,
    )
    db.commit()
    return res


@router.post("/shipping/shiprocket/webhook")
async def shiprocket_webhook(
    request: Request,
    x_api_key: Optional[str] = Header(default=None, alias="x-api-key"),
    db: Session = Depends(get_db),
) -> dict:
    """Token-verified Shiprocket tracking webhook."""
    if not verify_shiprocket_webhook_token(x_api_key or ""):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Shiprocket webhook token.",
        )
    payload = await request.json()
    awb = str(payload.get("awb") or "").strip()
    new_status = str(payload.get("current_status") or "").strip()
    if not awb:
        return {"ok": True, "ignored": True}

    order = db.execute(
        select(Order).where(Order.shiprocket_awb_code == awb)
    ).scalar_one_or_none()
    if not order:
        return {"ok": True, "order_found": False}

    if new_status:
        order.shiprocket_tracking_status = new_status[:120]
        order.updated_at = utcnow()
        db.commit()
    return {"ok": True, "awb": awb, "current_status": new_status}

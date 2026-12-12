"""Admin order management, status transitions, and payment verification."""

import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.api.v1.orders import serialize_order_detail
from app.core.database import get_db, utcnow
from app.models.order import Order, OrderItem, OrderStatusHistory, Payment
from app.schemas.order import (
    AdminOrderStatusUpdateIn,
    AdminPaymentUpdateIn,
    OrderDetailOut,
    OrderSummaryOut,
)
from app.services.order_service import ALLOWED_ADMIN_TRANSITIONS, cancel_order_transaction
from app.services.report_service import order_to_summary

router = APIRouter(prefix="/admin/orders", tags=["admin-orders"])


@router.get("", response_model=List[OrderSummaryOut])
def admin_list_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None, max_length=120),
    _principal: AdminPrincipal = Depends(require_permission("orders.read")),
    db: Session = Depends(get_db),
) -> List[OrderSummaryOut]:
    stmt = select(Order).order_by(Order.created_at.desc())
    if status_filter:
        stmt = stmt.where(Order.status == status_filter)
    orders = db.execute(stmt).scalars().all()
    if search and search.strip():
        term_lower = search.strip().lower()
        orders = [
            o
            for o in orders
            if term_lower in o.order_number.lower()
            or term_lower in o.customer_name_snapshot.lower()
            or term_lower in o.customer_email_snapshot.lower()
            or term_lower in o.customer_mobile_snapshot.lower()
        ]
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
    return [order_to_summary(o, counts.get(o.id, 0)) for o in orders]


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
    return serialize_order_detail(order)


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
        order.status = payload.status
        order.updated_at = now
        if payload.status == "delivered" and order.payment_method == "cod":
            order.payment_status = "paid"
            for p in db.execute(select(Payment).where(Payment.order_id == order.id)).scalars():
                p.status = "paid"
                p.verified_by_admin_id = principal.user.id
                p.verified_at = now

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                status=payload.status,
                note=payload.note or f"Updated to {payload.status}",
                changed_by_user_id=principal.user.id,
            )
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

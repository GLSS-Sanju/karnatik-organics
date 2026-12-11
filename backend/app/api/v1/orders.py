"""Customer checkout, order history, order tracking, and cancellation endpoints."""

from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_customer, require_csrf
from app.core.database import get_db
from app.core.rate_limit import get_client_ip, rate_limiter
from app.models.order import Order, OrderItem
from app.models.user import User
from app.schemas.order import (
    CancelOrderIn,
    CheckoutIn,
    OrderDetailOut,
    OrderItemOut,
    OrderStatusHistoryOut,
    OrderSummaryOut,
    PaymentOut,
)
from app.services.order_service import cancel_order_transaction, place_order_transaction
from app.services.report_service import order_to_summary

router = APIRouter(tags=["orders"])


def serialize_order_detail(order: Order) -> OrderDetailOut:
    item_count = sum(i.quantity for i in order.items)
    return OrderDetailOut(
        id=order.id,
        order_number=order.order_number,
        customer_name_snapshot=order.customer_name_snapshot,
        customer_email_snapshot=order.customer_email_snapshot,
        customer_mobile_snapshot=order.customer_mobile_snapshot,
        subtotal_inr=Decimal(order.subtotal_inr),
        shipping_charge_inr=Decimal(order.shipping_charge_inr),
        total_inr=Decimal(order.total_inr),
        status=order.status,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        item_count=item_count,
        created_at=order.created_at,
        updated_at=order.updated_at,
        shipping_address_snapshot=order.shipping_address_snapshot,
        customer_notes=order.customer_notes,
        cancelled_reason=order.cancelled_reason,
        items=[
            OrderItemOut(
                id=i.id,
                product_id=i.product_id,
                product_name_snapshot=i.product_name_snapshot,
                weight_grams_snapshot=i.weight_grams_snapshot,
                unit_price_inr=Decimal(i.unit_price_inr),
                quantity=i.quantity,
                line_total_inr=Decimal(i.line_total_inr),
            )
            for i in order.items
        ],
        payments=[
            PaymentOut(
                id=p.id,
                method=p.method,
                amount_inr=Decimal(p.amount_inr),
                status=p.status,
                reference_id=p.reference_id,
                verified_at=p.verified_at,
                created_at=p.created_at,
            )
            for p in order.payments
        ],
        status_history=[
            OrderStatusHistoryOut(
                id=h.id,
                status=h.status,
                note=h.note,
                created_at=h.created_at,
            )
            for h in order.status_history
        ],
    )


@router.post(
    "/checkout",
    response_model=OrderDetailOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def checkout_order(
    payload: CheckoutIn,
    request: Request,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Place an order atomically with server-verified pricing and stock locks."""
    rate_limiter.check("checkout", get_client_ip(request), max_requests=10, window_seconds=120)
    order = place_order_transaction(db, customer, payload)
    loaded = (
        db.execute(
            select(Order)
            .options(
                joinedload(Order.items),
                joinedload(Order.payments),
                joinedload(Order.status_history),
            )
            .where(Order.id == order.id)
        )
        .unique()
        .scalar_one()
    )
    return serialize_order_detail(loaded)


@router.get("/orders", response_model=List[OrderSummaryOut])
def list_my_orders(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> List[OrderSummaryOut]:
    """List only orders owned by the authenticated customer."""
    orders = db.execute(
        select(Order).where(Order.user_id == customer.id).order_by(Order.created_at.desc())
    ).scalars().all()
    if not orders:
        return []
    counts = {
        oid: int(qty)
        for oid, qty in db.execute(
            select(OrderItem.order_id, func.coalesce(func.sum(OrderItem.quantity), 0))
            .where(OrderItem.order_id.in_([o.id for o in orders]))
            .group_by(OrderItem.order_id)
        )
    }
    return [order_to_summary(o, counts.get(o.id, 0)) for o in orders]


@router.get("/orders/{order_number}", response_model=OrderDetailOut)
def get_my_order_detail(
    order_number: str,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Fetch order details strictly checking ownership (`user_id == customer.id`)."""
    order = (
        db.execute(
            select(Order)
            .options(
                joinedload(Order.items),
                joinedload(Order.payments),
                joinedload(Order.status_history),
            )
            .where(Order.order_number == order_number.strip(), Order.user_id == customer.id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return serialize_order_detail(order)


@router.post("/orders/{order_number}/cancel", response_model=OrderDetailOut, dependencies=[Depends(require_csrf)])
def cancel_my_order(
    order_number: str,
    payload: CancelOrderIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> OrderDetailOut:
    """Allow customer self-cancellation only before processing/shipping."""
    order = db.execute(
        select(Order).where(Order.order_number == order_number.strip(), Order.user_id == customer.id)
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    cancel_order_transaction(
        db,
        order,
        reason=payload.reason,
        actor_user_id=customer.id,
        is_admin=False,
    )
    loaded = (
        db.execute(
            select(Order)
            .options(
                joinedload(Order.items),
                joinedload(Order.payments),
                joinedload(Order.status_history),
            )
            .where(Order.id == order.id)
        )
        .unique()
        .scalar_one()
    )
    return serialize_order_detail(loaded)

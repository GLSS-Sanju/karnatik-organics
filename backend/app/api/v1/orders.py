"""Customer checkout, order history, order tracking, and cancellation endpoints."""

import re
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_customer, require_csrf
from app.core.cache import public_cache
from app.core.database import get_db
from app.core.rate_limit import get_client_ip, rate_limiter
from app.models.order import InventoryReservation, Order, OrderItem
from app.models.user import User
from app.schemas.order import (
    CancelOrderIn,
    CheckoutIn,
    CouponValidateIn,
    CouponValidateOut,
    LocationVerifyIn,
    LocationVerifyOut,
    OrderDetailOut,
    OrderItemOut,
    OrderStatusHistoryOut,
    OrderSummaryOut,
    PaymentOut,
    ReservationHoldOut,
)
from app.services.coupon_service import validate_coupon_for_user
from app.services.location_service import evaluate_address_location_match
from app.services.order_service import (
    build_cart_response,
    calculate_shipping,
    cancel_order_transaction,
    get_store_settings,
    place_order_transaction,
    reserve_checkout_stock,
    validate_gps_coordinates_if_provided,
)
from app.services.report_service import compute_cancel_state, order_to_summary

router = APIRouter(tags=["orders"])
_PIN_RE = re.compile(r"^[1-9]\d{5}$")


def serialize_order_detail(
    order: Order, *, include_customer_otp: bool = False
) -> OrderDetailOut:
    item_count = sum(i.quantity for i in order.items)
    can_cancel, cancel_reason, window_end = compute_cancel_state(order)
    customer_otp = None
    if (
        include_customer_otp
        and order.delivery_otp_encrypted
        and order.status not in ("delivered", "cancelled")
    ):
        customer_otp = order.delivery_otp_encrypted
    return OrderDetailOut(
        id=order.id,
        order_number=order.order_number,
        customer_name_snapshot=order.customer_name_snapshot,
        customer_email_snapshot=order.customer_email_snapshot,
        customer_mobile_snapshot=order.customer_mobile_snapshot,
        subtotal_inr=Decimal(order.subtotal_inr),
        discount_inr=Decimal(order.discount_inr or 0),
        coupon_code=order.coupon_code,
        coupon_discount_percent=(
            Decimal(order.coupon_discount_percent) if order.coupon_discount_percent is not None else None
        ),
        shipping_charge_inr=Decimal(order.shipping_charge_inr),
        total_inr=Decimal(order.total_inr),
        invoice_number=getattr(order, "invoice_number", None),
        gst_enabled_snapshot=bool(getattr(order, "gst_enabled_snapshot", False)),
        gstin_snapshot=str(getattr(order, "gstin_snapshot", "") or ""),
        gst_price_mode_snapshot=str(getattr(order, "gst_price_mode_snapshot", "inclusive") or "inclusive"),
        gst_place_of_supply=str(getattr(order, "gst_place_of_supply", "") or ""),
        taxable_value_inr=Decimal(getattr(order, "taxable_value_inr", 0) or 0),
        cgst_inr=Decimal(getattr(order, "cgst_inr", 0) or 0),
        sgst_inr=Decimal(getattr(order, "sgst_inr", 0) or 0),
        igst_inr=Decimal(getattr(order, "igst_inr", 0) or 0),
        total_gst_inr=Decimal(getattr(order, "total_gst_inr", 0) or 0),
        razorpay_order_id=getattr(order, "razorpay_order_id", None),
        razorpay_payment_id=getattr(order, "razorpay_payment_id", None),
        razorpay_refund_id=getattr(order, "razorpay_refund_id", None),
        shiprocket_order_id=getattr(order, "shiprocket_order_id", None),
        shiprocket_shipment_id=getattr(order, "shiprocket_shipment_id", None),
        shiprocket_awb_code=getattr(order, "shiprocket_awb_code", None),
        shiprocket_courier_name=getattr(order, "shiprocket_courier_name", None),
        shiprocket_tracking_status=getattr(order, "shiprocket_tracking_status", None),
        shiprocket_tracking_url=getattr(order, "shiprocket_tracking_url", None),
        status=order.status,
        tracking_stage=order.tracking_stage or order.status,
        tracking_location=order.tracking_location,
        expected_delivery_date=order.expected_delivery_date,
        confirmed_at=order.confirmed_at,
        delivered_at=order.delivered_at,
        gps_verified=bool(order.gps_verified),
        assigned_delivery_user_id=order.assigned_delivery_user_id,
        delivery_otp_ready=bool(order.delivery_otp_hash),
        delivery_otp_verified_at=order.delivery_otp_verified_at,
        delivery_override_reason=order.delivery_override_reason,
        customer_delivery_otp=customer_otp,
        gps_latitude=Decimal(order.gps_latitude) if order.gps_latitude is not None else None,
        gps_longitude=Decimal(order.gps_longitude) if order.gps_longitude is not None else None,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        item_count=item_count,
        can_cancel=can_cancel,
        cancel_locked_reason=cancel_reason,
        cancel_window_expires_at=window_end,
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
                original_unit_price_inr=(
                    Decimal(i.original_unit_price_inr) if i.original_unit_price_inr is not None else None
                ),
                unit_price_inr=Decimal(i.unit_price_inr),
                quantity=i.quantity,
                line_total_inr=Decimal(i.line_total_inr),
                hsn_code_snapshot=getattr(i, "hsn_code_snapshot", None),
                gst_percent_snapshot=Decimal(getattr(i, "gst_percent_snapshot", 0) or 0),
                taxable_value_inr=Decimal(getattr(i, "taxable_value_inr", 0) or 0),
                gst_amount_inr=Decimal(getattr(i, "gst_amount_inr", 0) or 0),
                cgst_inr=Decimal(getattr(i, "cgst_inr", 0) or 0),
                sgst_inr=Decimal(getattr(i, "sgst_inr", 0) or 0),
                igst_inr=Decimal(getattr(i, "igst_inr", 0) or 0),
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
                location=h.location,
                created_at=h.created_at,
            )
            for h in order.status_history
        ],
    )


@router.post("/checkout/reserve", response_model=ReservationHoldOut, dependencies=[Depends(require_csrf)])
def reserve_checkout_inventory(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> ReservationHoldOut:
    """Create a 10-15 minute exclusive low-stock reservation hold for active checkout."""
    hold_minutes, expires_at, items_summary = reserve_checkout_stock(db, customer)
    return ReservationHoldOut(
        hold_minutes=hold_minutes,
        expires_at=expires_at,
        reserved_items=items_summary,
    )


@router.delete("/checkout/reserve", dependencies=[Depends(require_csrf)])
def release_checkout_inventory(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    """Release any active checkout stock reservation owned by the current customer."""
    for res in db.execute(
        select(InventoryReservation).where(
            InventoryReservation.user_id == customer.id,
            InventoryReservation.status == "active",
        )
    ).scalars():
        res.status = "released"
    db.commit()
    return {"message": "Checkout hold released."}


@router.post("/checkout/apply-coupon", response_model=CouponValidateOut, dependencies=[Depends(require_csrf)])
def apply_checkout_coupon(
    payload: CouponValidateIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CouponValidateOut:
    """Validate and preview a single-use, member-limited, or lucky 10-15% coupon on current cart."""
    cart = build_cart_response(db, customer.id)
    if cart.item_count <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your cart is empty.")
    coupon, applied_pct, discount_inr, slots_remaining = validate_coupon_for_user(
        db, payload.code, customer.id, cart.subtotal_inr, lock_for_update=False
    )
    store_settings = get_store_settings(db)
    discounted_sub = max(Decimal("0.00"), cart.subtotal_inr - discount_inr).quantize(Decimal("0.01"))
    shipping = calculate_shipping(discounted_sub, store_settings).quantize(Decimal("0.01"))
    total = (discounted_sub + shipping).quantize(Decimal("0.01"))
    return CouponValidateOut(
        code=coupon.code,
        description=coupon.description,
        discount_mode=coupon.discount_mode,
        applied_percent=applied_pct,
        discount_inr=discount_inr,
        subtotal_inr=cart.subtotal_inr,
        shipping_charge_inr=shipping,
        total_inr=total,
        slots_remaining=slots_remaining,
    )


@router.post("/checkout/verify-location", response_model=LocationVerifyOut, dependencies=[Depends(require_csrf)])
def verify_delivery_location(
    payload: LocationVerifyIn,
    _customer: User = Depends(get_current_customer),
) -> LocationVerifyOut:
    """Verify Indian PIN code and compare typed address against GPS/map location."""
    pin = payload.postal_code.strip()
    if not _PIN_RE.match(pin):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid 6-digit Indian PIN code.",
        )

    gps_ok = payload.gps_latitude is not None and payload.gps_longitude is not None
    if payload.gps_latitude is not None or payload.gps_longitude is not None:
        validate_gps_coordinates_if_provided(payload.gps_latitude, payload.gps_longitude, True)

    result = evaluate_address_location_match(
        postal_code=pin,
        state=payload.state,
        address_line1=payload.address_line1,
        address_line2=payload.address_line2,
        landmark=payload.landmark,
        city=payload.city,
        gps_latitude=float(payload.gps_latitude) if gps_ok else None,  # type: ignore[arg-type]
        gps_longitude=float(payload.gps_longitude) if gps_ok else None,  # type: ignore[arg-type]
    )
    return LocationVerifyOut(**result)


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
    """Place an order atomically with server-verified pricing, stock locks, and idempotency."""
    rate_limiter.check("checkout", get_client_ip(request), max_requests=10, window_seconds=120)

    raw_idemp = (request.headers.get("X-Idempotency-Key") or "").strip()
    idemp_key: Optional[str] = None
    if raw_idemp and re.fullmatch(r"[A-Za-z0-9_-]{8,100}", raw_idemp):
        idemp_key = f"idemp:checkout:{customer.id}:{raw_idemp}"
        cached = public_cache.get_json(idemp_key)
        if cached and cached.get("order_id"):
            try:
                existing_id = uuid.UUID(str(cached["order_id"]))
                existing_loaded = (
                    db.execute(
                        select(Order)
                        .options(
                            joinedload(Order.items),
                            joinedload(Order.payments),
                            joinedload(Order.status_history),
                        )
                        .where(Order.id == existing_id, Order.user_id == customer.id)
                    )
                    .unique()
                    .scalar_one_or_none()
                )
                if existing_loaded:
                    return serialize_order_detail(existing_loaded, include_customer_otp=True)
            except (ValueError, TypeError):
                pass

    order = place_order_transaction(db, customer, payload)
    if idemp_key:
        public_cache.set_json(idemp_key, {"order_id": str(order.id)}, ttl_seconds=900)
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
    return serialize_order_detail(loaded, include_customer_otp=True)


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
    return [order_to_summary(o, counts.get(o.id, 0), include_customer_otp=True) for o in orders]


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
    return serialize_order_detail(order, include_customer_otp=True)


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

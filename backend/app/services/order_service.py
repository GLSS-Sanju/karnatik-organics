"""Transactional cart, checkout, inventory reservation, and order lifecycle services."""

import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import utcnow
from app.models.operations import StoreSettings
from app.models.order import (
    Address,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
)
from app.models.product import Inventory, InventoryTransaction, Product
from app.models.user import CustomerProfile, User
from app.schemas.order import CartItemOut, CartOut, CheckoutIn

ALLOWED_ADMIN_TRANSITIONS: Dict[str, List[str]] = {
    "order_placed": ["order_confirmed", "cancelled"],
    "order_confirmed": ["processing", "cancelled"],
    "processing": ["shipped", "cancelled"],
    "shipped": ["out_for_delivery"],
    "out_for_delivery": ["delivered"],
    "delivered": [],
    "cancelled": [],
}


def get_store_settings(db: Session) -> StoreSettings:
    """Fetch singleton store settings row, creating default if missing."""
    settings_row = db.execute(select(StoreSettings).where(StoreSettings.id == 1)).scalar_one_or_none()
    if not settings_row:
        settings_row = StoreSettings(id=1)
        db.add(settings_row)
        db.flush()
    return settings_row


def calculate_shipping(subtotal: Decimal, store_settings: StoreSettings) -> Decimal:
    """Calculate shipping fee in INR strictly from server store settings."""
    if subtotal <= Decimal("0.00"):
        return Decimal("0.00")
    threshold = Decimal(store_settings.free_shipping_threshold_inr)
    fee = Decimal(store_settings.shipping_fee_inr)
    if threshold > Decimal("0.00") and subtotal >= threshold:
        return Decimal("0.00")
    return fee


def get_or_create_cart(db: Session, user_id: uuid.UUID) -> Cart:
    """Fetch or create a customer's persistent shopping cart."""
    cart = db.execute(select(Cart).where(Cart.user_id == user_id)).scalar_one_or_none()
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.flush()
    return cart


def build_cart_response(db: Session, user_id: uuid.UUID) -> CartOut:
    """Build server-priced cart summary validated against current active products and stock."""
    cart = get_or_create_cart(db, user_id)
    stmt = (
        select(CartItem)
        .options(
            joinedload(CartItem.product).joinedload(Product.inventory),
            joinedload(CartItem.product).joinedload(Product.images),
        )
        .where(CartItem.cart_id == cart.id)
    )
    rows = db.execute(stmt).unique().scalars().all()
    store_settings = get_store_settings(db)

    items_out: List[CartItemOut] = []
    subtotal = Decimal("0.00")
    item_count = 0

    for row in rows:
        product = row.product
        if not product or not product.is_active:
            continue
        inv = product.inventory
        available = inv.available_quantity if inv else 0
        stock_status = inv.stock_status if inv else "out_of_stock"
        unit_price = Decimal(product.price_inr)
        line_total = (unit_price * row.quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        item_count += row.quantity

        primary_img = None
        if product.images:
            primaries = [img for img in product.images if img.is_primary]
            primary_img = (primaries[0] if primaries else product.images[0]).file_path

        items_out.append(
            CartItemOut(
                product_id=product.id,
                slug=product.slug,
                name=product.name,
                weight_grams=product.weight_grams,
                unit_price_inr=unit_price,
                quantity=row.quantity,
                line_total_inr=line_total,
                available_quantity=available,
                stock_status=stock_status,
                primary_image=primary_img,
            )
        )

    shipping = calculate_shipping(subtotal, store_settings)
    total = (subtotal + shipping).quantize(Decimal("0.01"))

    return CartOut(
        items=items_out,
        item_count=item_count,
        subtotal_inr=subtotal.quantize(Decimal("0.01")),
        shipping_charge_inr=shipping.quantize(Decimal("0.01")),
        free_shipping_threshold_inr=Decimal(store_settings.free_shipping_threshold_inr).quantize(
            Decimal("0.01")
        ),
        total_inr=total,
    )


def _generate_order_number() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    rand_part = secrets.token_hex(3).upper()
    return f"KO-{date_part}-{rand_part}"


def place_order_transaction(
    db: Session,
    customer: User,
    payload: CheckoutIn,
) -> Order:
    """Atomically validate stock with row locks, compute totals, create order, and clear cart."""
    store_settings = get_store_settings(db)
    app_settings = get_settings()

    # Validate payment method enabled on server
    if payload.payment_method == "cod" and not store_settings.cod_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cash on Delivery is currently disabled.",
        )
    if payload.payment_method == "upi_manual":
        if not store_settings.upi_manual_enabled or not store_settings.upi_vpa:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="UPI manual payment is not configured.",
            )
    if payload.payment_method == "gateway" and not app_settings.payment_gateway_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Online payment gateway is not enabled on this server.",
        )

    # Resolve shipping address strictly belonging to customer
    shipping_snapshot: Dict[str, Optional[str]]
    if payload.address_id:
        addr = db.execute(
            select(Address).where(Address.id == payload.address_id, Address.user_id == customer.id)
        ).scalar_one_or_none()
        if not addr:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected delivery address was not found.",
            )
        shipping_snapshot = {
            "recipient_name": addr.recipient_name,
            "mobile_number": addr.mobile_number,
            "address_line1": addr.address_line1,
            "address_line2": addr.address_line2,
            "landmark": addr.landmark,
            "city": addr.city,
            "state": addr.state,
            "postal_code": addr.postal_code,
        }
    elif payload.new_address:
        na = payload.new_address
        if payload.save_new_address:
            if na.is_default:
                for existing_addr in db.execute(
                    select(Address).where(Address.user_id == customer.id)
                ).scalars():
                    existing_addr.is_default = False
            db.add(
                Address(
                    user_id=customer.id,
                    recipient_name=na.recipient_name,
                    mobile_number=na.mobile_number,
                    address_line1=na.address_line1,
                    address_line2=na.address_line2,
                    landmark=na.landmark,
                    city=na.city,
                    state=na.state,
                    postal_code=na.postal_code,
                    is_default=na.is_default,
                )
            )
        shipping_snapshot = {
            "recipient_name": na.recipient_name,
            "mobile_number": na.mobile_number,
            "address_line1": na.address_line1,
            "address_line2": na.address_line2,
            "landmark": na.landmark,
            "city": na.city,
            "state": na.state,
            "postal_code": na.postal_code,
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select or enter a delivery address.",
        )

    # Load cart items
    cart = get_or_create_cart(db, customer.id)
    cart_items = db.execute(
        select(CartItem).where(CartItem.cart_id == cart.id).order_by(CartItem.product_id)
    ).scalars().all()
    if not cart_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your shopping cart is empty.",
        )

    # Deterministic sorted product IDs prevent concurrent lock deadlocks
    product_ids = sorted({item.product_id for item in cart_items})
    products_by_id = {
        p.id: p
        for p in db.execute(select(Product).where(Product.id.in_(product_ids))).scalars().all()
    }
    inventories_by_pid = {
        inv.product_id: inv
        for inv in db.execute(
            select(Inventory)
            .where(Inventory.product_id.in_(product_ids))
            .order_by(Inventory.product_id)
            .with_for_update()
        )
        .scalars()
        .all()
    }

    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == customer.id)
    ).scalar_one_or_none()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer profile is incomplete.",
        )

    subtotal = Decimal("0.00")
    order_items_to_create: List[Tuple[Product, Inventory, int, Decimal, Decimal]] = []

    for ci in cart_items:
        product = products_by_id.get(ci.product_id)
        inv = inventories_by_pid.get(ci.product_id)
        if not product or not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="One or more items in your cart are no longer available.",
            )
        if not inv or inv.available_quantity < ci.quantity:
            avail = inv.available_quantity if inv else 0
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for {product.name}. Only {avail} left.",
            )

        unit_price = Decimal(product.price_inr).quantize(Decimal("0.01"))
        line_total = (unit_price * ci.quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        order_items_to_create.append((product, inv, ci.quantity, unit_price, line_total))

    shipping_charge = calculate_shipping(subtotal, store_settings).quantize(Decimal("0.01"))
    total_amount = (subtotal + shipping_charge).quantize(Decimal("0.01"))

    if payload.payment_method == "cod":
        initial_payment_status = "pending_collection"
    elif payload.payment_method == "upi_manual":
        initial_payment_status = "verification_pending"
    else:
        initial_payment_status = "verification_pending"

    order = Order(
        order_number=_generate_order_number(),
        user_id=customer.id,
        customer_name_snapshot=profile.full_name,
        customer_email_snapshot=customer.email,
        customer_mobile_snapshot=profile.mobile_number,
        shipping_address_snapshot=shipping_snapshot,
        subtotal_inr=subtotal.quantize(Decimal("0.01")),
        shipping_charge_inr=shipping_charge,
        total_inr=total_amount,
        status="order_placed",
        payment_method=payload.payment_method,
        payment_status=initial_payment_status,
        customer_notes=payload.customer_notes,
    )
    db.add(order)
    db.flush()

    for product, inv, qty, unit_price, line_total in order_items_to_create:
        inv.available_quantity -= qty
        inv.updated_at = utcnow()
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                product_name_snapshot=product.name,
                weight_grams_snapshot=product.weight_grams,
                unit_price_inr=unit_price,
                quantity=qty,
                line_total_inr=line_total,
            )
        )
        db.add(
            InventoryTransaction(
                product_id=product.id,
                quantity_delta=-qty,
                quantity_after=inv.available_quantity,
                reason="order_placed",
                reference_order_id=order.id,
                performed_by_user_id=customer.id,
                note=f"Order {order.order_number}",
            )
        )

    db.add(
        Payment(
            order_id=order.id,
            method=payload.payment_method,
            amount_inr=total_amount,
            status=initial_payment_status,
            reference_id=payload.upi_reference_id,
        )
    )
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="order_placed",
            note="Order placed successfully.",
            changed_by_user_id=customer.id,
        )
    )

    # Clear cart inside the same atomic transaction
    for ci in cart_items:
        db.delete(ci)

    db.commit()
    db.refresh(order)
    return order


def cancel_order_transaction(
    db: Session,
    order: Order,
    reason: Optional[str],
    actor_user_id: uuid.UUID,
    is_admin: bool = False,
) -> Order:
    """Cancel an eligible order and atomically restore reserved inventory."""
    allowed_states = (
        {"order_placed", "order_confirmed", "processing"}
        if is_admin
        else {"order_placed", "order_confirmed"}
    )
    if order.status not in allowed_states:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order cannot be cancelled when status is '{order.status}'.",
        )

    items = db.execute(select(OrderItem).where(OrderItem.order_id == order.id)).scalars().all()
    product_ids = sorted({item.product_id for item in items})
    inventories_by_pid = (
        {
            inv.product_id: inv
            for inv in db.execute(
                select(Inventory)
                .where(Inventory.product_id.in_(product_ids))
                .order_by(Inventory.product_id)
                .with_for_update()
            )
            .scalars()
            .all()
        }
        if product_ids
        else {}
    )

    for item in items:
        inv = inventories_by_pid.get(item.product_id)
        if inv:
            inv.available_quantity += item.quantity
            inv.updated_at = utcnow()
            db.add(
                InventoryTransaction(
                    product_id=item.product_id,
                    quantity_delta=item.quantity,
                    quantity_after=inv.available_quantity,
                    reason="order_cancelled",
                    reference_order_id=order.id,
                    performed_by_user_id=actor_user_id,
                    note=f"Restored from cancelled order {order.order_number}",
                )
            )

    order.status = "cancelled"
    order.cancelled_reason = reason or "Cancelled"
    order.updated_at = utcnow()
    if order.payment_status == "paid":
        order.payment_status = "refunded"

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="cancelled",
            note=order.cancelled_reason,
            changed_by_user_id=actor_user_id,
        )
    )
    db.commit()
    db.refresh(order)
    return order

"""Transactional cart, checkout, inventory reservation, and order lifecycle services."""

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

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
    CouponRedemption,
    InventoryReservation,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
)
from app.models.product import Inventory, InventoryTransaction, Product
from app.models.user import CustomerProfile, User
from app.schemas.order import CartItemOut, CartOut, CheckoutIn
from app.services.coupon_service import validate_coupon_for_user
from app.services.gst_service import compute_order_gst_breakdown, generate_invoice_number
from app.services.notification_service import create_order_placed_notification, ensure_utc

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


def expire_stale_reservations(db: Session) -> None:
    """Mark expired inventory checkout holds as expired."""
    now = utcnow()
    rows = db.execute(
        select(InventoryReservation).where(InventoryReservation.status == "active")
    ).scalars().all()
    for res in rows:
        if ensure_utc(res.expires_at) <= now:
            res.status = "expired"


def get_other_reservations_map(
    db: Session, product_ids: List[uuid.UUID], exclude_user_id: uuid.UUID
) -> Tuple[Dict[uuid.UUID, int], Dict[uuid.UUID, datetime]]:
    """Return active unexpired stock holds held by other shoppers per product."""
    if not product_ids:
        return {}, {}
    now = utcnow()
    rows = db.execute(
        select(InventoryReservation).where(
            InventoryReservation.product_id.in_(product_ids),
            InventoryReservation.status == "active",
            InventoryReservation.user_id != exclude_user_id,
        )
    ).scalars().all()
    qty_map: Dict[uuid.UUID, int] = {}
    exp_map: Dict[uuid.UUID, datetime] = {}
    for res in rows:
        exp = ensure_utc(res.expires_at)
        if exp <= now:
            res.status = "expired"
            continue
        qty_map[res.product_id] = qty_map.get(res.product_id, 0) + res.quantity
        prev_exp = exp_map.get(res.product_id)
        if prev_exp is None or exp < prev_exp:
            exp_map[res.product_id] = exp
    return qty_map, exp_map


def validate_gps_coordinates_if_provided(
    gps_latitude: Optional[Decimal],
    gps_longitude: Optional[Decimal],
    gps_verified: bool,
) -> None:
    """Ensure GPS coordinates, when verified or supplied, fall within serviceable Indian bounds."""
    if gps_latitude is None and gps_longitude is None:
        if gps_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="GPS verification flagged without coordinates.",
            )
        return
    if gps_latitude is None or gps_longitude is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both GPS latitude and longitude are required.",
        )
    lat = float(gps_latitude)
    lon = float(gps_longitude)
    if not (6.0 <= lat <= 38.0 and 67.0 <= lon <= 98.0):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Entered GPS coordinates appear outside our India delivery service area.",
        )


def build_cart_response(db: Session, user_id: uuid.UUID) -> CartOut:
    """Build server-priced cart summary validated against current active products, stock, and holds."""
    cart = get_or_create_cart(db, user_id)
    expire_stale_reservations(db)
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

    pids = [r.product_id for r in rows]
    other_qty_map, _ = get_other_reservations_map(db, pids, user_id)

    own_active = db.execute(
        select(InventoryReservation).where(
            InventoryReservation.user_id == user_id,
            InventoryReservation.status == "active",
        )
    ).scalars().all()
    now = utcnow()
    own_expiries = [ensure_utc(r.expires_at) for r in own_active if ensure_utc(r.expires_at) > now]
    active_hold_expires_at = min(own_expiries) if own_expiries else None

    items_out: List[CartItemOut] = []
    subtotal = Decimal("0.00")
    item_count = 0

    for row in rows:
        product = row.product
        if not product or not product.is_active:
            continue
        inv = product.inventory
        available = inv.available_quantity if inv else 0
        reserved_others = other_qty_map.get(product.id, 0)
        effective_avail = max(0, available - reserved_others)
        stock_status = inv.stock_status if inv else "out_of_stock"
        orig_price = Decimal(product.price_inr).quantize(Decimal("0.01"))
        disc_pct = Decimal(product.discount_percent or 0).quantize(Decimal("0.01"))
        unit_price = product.effective_price_inr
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
                original_unit_price_inr=orig_price,
                discount_percent=disc_pct,
                unit_price_inr=unit_price,
                quantity=row.quantity,
                line_total_inr=line_total,
                available_quantity=available,
                effective_available_quantity=effective_avail,
                reserved_by_others=reserved_others,
                stock_status=stock_status,
                primary_image=primary_img,
            )
        )

    shipping = calculate_shipping(subtotal, store_settings)
    gst_enabled = bool(getattr(store_settings, "gst_enabled", False))
    gst_price_mode = str(getattr(store_settings, "gst_price_mode", "inclusive") or "inclusive")
    default_gst_pct = Decimal(getattr(store_settings, "default_gst_percent", Decimal("18.00")) or Decimal("18.00"))
    gst_lines = []
    for row in rows:
        product = row.product
        if not product or not product.is_active:
            continue
        p_gst = getattr(product, "gst_percent", None)
        eff_rate = Decimal(p_gst) if p_gst is not None else default_gst_pct
        gst_lines.append({
            "line_total_inr": (product.effective_price_inr * row.quantity).quantize(Decimal("0.01")),
            "gst_percent": eff_rate,
            "hsn_code": getattr(product, "hsn_code", None),
        })
    gst_info = compute_order_gst_breakdown(
        lines=gst_lines,
        discount_inr=Decimal("0.00"),
        gst_enabled=gst_enabled,
        price_mode=gst_price_mode,
        business_state=str(getattr(store_settings, "business_state", "Karnataka") or "Karnataka"),
        customer_state=str(getattr(store_settings, "business_state", "Karnataka") or "Karnataka"),
    )
    taxable_val = Decimal(str(gst_info.get("taxable_value_inr", Decimal("0.00"))))
    cgst_val = Decimal(str(gst_info.get("cgst_inr", Decimal("0.00"))))
    sgst_val = Decimal(str(gst_info.get("sgst_inr", Decimal("0.00"))))
    igst_val = Decimal(str(gst_info.get("igst_inr", Decimal("0.00"))))
    total_gst_val = Decimal(str(gst_info.get("total_gst_inr", Decimal("0.00"))))
    gst_addon = total_gst_val if (gst_enabled and gst_price_mode == "exclusive") else Decimal("0.00")
    total = (subtotal + gst_addon + shipping).quantize(Decimal("0.01"))

    return CartOut(
        items=items_out,
        item_count=item_count,
        subtotal_inr=subtotal.quantize(Decimal("0.01")),
        shipping_charge_inr=shipping.quantize(Decimal("0.01")),
        free_shipping_threshold_inr=Decimal(store_settings.free_shipping_threshold_inr).quantize(
            Decimal("0.01")
        ),
        total_inr=total,
        gst_enabled=gst_enabled,
        gst_price_mode=gst_price_mode,
        taxable_value_inr=taxable_val,
        cgst_inr=cgst_val,
        sgst_inr=sgst_val,
        igst_inr=igst_val,
        total_gst_inr=total_gst_val,
        active_hold_expires_at=active_hold_expires_at,
    )


def reserve_checkout_stock(
    db: Session, customer: User
) -> Tuple[int, datetime, List[Dict[str, Any]]]:
    """Grant the customer an exclusive 10-15 minute stock hold or block concurrent buyers."""
    store_settings = get_store_settings(db)
    hold_minutes = max(5, min(60, int(store_settings.reservation_hold_minutes or 15)))

    cart = get_or_create_cart(db, customer.id)
    cart_items = db.execute(
        select(CartItem).where(CartItem.cart_id == cart.id).order_by(CartItem.product_id)
    ).scalars().all()
    if not cart_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your shopping cart is empty.",
        )

    product_ids = sorted({ci.product_id for ci in cart_items})
    products_by_id = {
        p.id: p for p in db.execute(select(Product).where(Product.id.in_(product_ids))).scalars().all()
    }
    inventories_by_pid = {
        inv.product_id: inv
        for inv in db.execute(
            select(Inventory)
            .where(Inventory.product_id.in_(product_ids))
            .order_by(Inventory.product_id)
            .with_for_update()
        ).scalars().all()
    }

    expire_stale_reservations(db)
    # Release current user's old active holds so we issue a clean window for current cart
    for old_res in db.execute(
        select(InventoryReservation).where(
            InventoryReservation.user_id == customer.id,
            InventoryReservation.status == "active",
        )
    ).scalars():
        old_res.status = "released"

    other_qty_map, other_exp_map = get_other_reservations_map(db, product_ids, customer.id)
    now = utcnow()
    expires_at = now + timedelta(minutes=hold_minutes)
    reserved_summary: List[Dict[str, Any]] = []

    for ci in cart_items:
        product = products_by_id.get(ci.product_id)
        inv = inventories_by_pid.get(ci.product_id)
        if not product or not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="One or more items in your cart are unavailable.",
            )
        physical = inv.available_quantity if inv else 0
        held_others = other_qty_map.get(ci.product_id, 0)
        remaining_for_user = max(0, physical - held_others)
        if physical < ci.quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for {product.name}. Only {physical} left.",
            )
        if remaining_for_user < ci.quantity:
            next_free = other_exp_map.get(ci.product_id)
            wait_secs = max(1, int((next_free - now).total_seconds())) if next_free else hold_minutes * 60
            mins, secs = divmod(wait_secs, 60)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"{product.name} is temporarily held by another shopper at checkout. "
                    f"Please retry in {mins}m {secs}s if their order is not completed."
                ),
            )

        db.add(
            InventoryReservation(
                user_id=customer.id,
                product_id=ci.product_id,
                quantity=ci.quantity,
                status="active",
                expires_at=expires_at,
            )
        )
        reserved_summary.append(
            {
                "product_id": str(ci.product_id),
                "product_name": product.name,
                "quantity": ci.quantity,
            }
        )

    db.commit()
    return hold_minutes, expires_at, reserved_summary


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
    if payload.payment_method == "gateway" and not (
        app_settings.payment_gateway_enabled
        or app_settings.razorpay_configured
        or app_settings.mock_payments_allowed
    ):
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
    validate_gps_coordinates_if_provided(
        payload.gps_latitude, payload.gps_longitude, payload.gps_verified
    )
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

    expire_stale_reservations(db)
    other_qty_map, other_exp_map = get_other_reservations_map(db, product_ids, customer.id)

    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == customer.id)
    ).scalar_one_or_none()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer profile is incomplete.",
        )

    subtotal = Decimal("0.00")
    order_items_to_create: List[Tuple[Product, Inventory, int, Decimal, Decimal, Decimal]] = []

    for ci in cart_items:
        product = products_by_id.get(ci.product_id)
        inv = inventories_by_pid.get(ci.product_id)
        if not product or not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="One or more items in your cart are no longer available.",
            )
        physical = inv.available_quantity if inv else 0
        held_others = other_qty_map.get(ci.product_id, 0)
        remaining_for_user = max(0, physical - held_others)
        if not inv or physical < ci.quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for {product.name}. Only {physical} left.",
            )
        if remaining_for_user < ci.quantity:
            next_free = other_exp_map.get(ci.product_id)
            wait_secs = max(1, int((next_free - utcnow()).total_seconds())) if next_free else 900
            mins, secs = divmod(wait_secs, 60)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"{product.name} is temporarily locked by another shopper's active checkout. "
                    f"Try again in {mins}m {secs}s if uncompleted."
                ),
            )

        orig_price = Decimal(product.price_inr).quantize(Decimal("0.01"))
        unit_price = product.effective_price_inr
        line_total = (unit_price * ci.quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        order_items_to_create.append((product, inv, ci.quantity, orig_price, unit_price, line_total))

    coupon_obj = None
    applied_coupon_pct: Optional[Decimal] = None
    discount_inr = Decimal("0.00")
    if payload.coupon_code:
        coupon_obj, applied_coupon_pct, discount_inr, _ = validate_coupon_for_user(
            db, payload.coupon_code, customer.id, subtotal, lock_for_update=True
        )

    discounted_subtotal = max(Decimal("0.00"), subtotal - discount_inr).quantize(Decimal("0.01"))
    gst_enabled = bool(getattr(store_settings, "gst_enabled", False))
    gst_mode = str(getattr(store_settings, "gst_price_mode", "inclusive") or "inclusive")
    default_gst_rate = Decimal(getattr(store_settings, "default_gst_percent", Decimal("18.00")) or Decimal("0.00"))
    gst_calc = compute_order_gst_breakdown(
        lines=[
            {
                "line_total_inr": lt,
                "gst_percent": (
                    Decimal(prod.gst_percent) if prod.gst_percent is not None else default_gst_rate
                ),
                "hsn_code": prod.hsn_code,
            }
            for prod, _inv, _qty, _orig, _unit, lt in order_items_to_create
        ],
        discount_inr=discount_inr,
        gst_enabled=gst_enabled,
        price_mode=gst_mode,
        business_state=str(getattr(store_settings, "business_state", "Karnataka") or "Karnataka"),
        customer_state=str(shipping_snapshot.get("state") or ""),
    )
    gst_added = Decimal(str(gst_calc["gst_added_to_total_inr"]))
    shipping_charge = calculate_shipping(discounted_subtotal, store_settings).quantize(Decimal("0.01"))
    total_amount = (discounted_subtotal + gst_added + shipping_charge).quantize(Decimal("0.01"))
    inv_num = (
        generate_invoice_number(str(getattr(store_settings, "invoice_prefix", "KO-INV") or "KO-INV"))
        if gst_enabled
        else None
    )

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
        discount_inr=discount_inr,
        coupon_code=coupon_obj.code if coupon_obj else None,
        coupon_discount_percent=applied_coupon_pct,
        shipping_charge_inr=shipping_charge,
        total_inr=total_amount,
        invoice_number=inv_num,
        gst_enabled_snapshot=gst_enabled,
        gstin_snapshot=str(getattr(store_settings, "gstin", "") or "") if gst_enabled else "",
        gst_price_mode_snapshot=gst_mode,
        gst_place_of_supply=str(shipping_snapshot.get("state") or ""),
        taxable_value_inr=Decimal(str(gst_calc["taxable_value_inr"])),
        cgst_inr=Decimal(str(gst_calc["cgst_inr"])),
        sgst_inr=Decimal(str(gst_calc["sgst_inr"])),
        igst_inr=Decimal(str(gst_calc["igst_inr"])),
        total_gst_inr=Decimal(str(gst_calc["total_gst_inr"])),
        status="order_placed",
        tracking_stage="order_placed",
        tracking_location="Order Received",
        gps_latitude=payload.gps_latitude,
        gps_longitude=payload.gps_longitude,
        gps_verified=payload.gps_verified,
        payment_method=payload.payment_method,
        payment_status=initial_payment_status,
        customer_notes=payload.customer_notes,
    )
    db.add(order)
    db.flush()

    created_order_items: List[OrderItem] = []
    gst_line_snaps = list(gst_calc["lines"])  # type: ignore[arg-type]
    for (product, inv, qty, orig_price, unit_price, line_total), gsnap in zip(
        order_items_to_create, gst_line_snaps
    ):
        inv.available_quantity -= qty
        inv.updated_at = utcnow()
        oi = OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name_snapshot=product.name,
            weight_grams_snapshot=product.weight_grams,
            original_unit_price_inr=orig_price,
            unit_price_inr=unit_price,
            unit_cost_inr=Decimal(product.cost_price_inr or 0).quantize(Decimal("0.01")),
            quantity=qty,
            line_total_inr=line_total,
            hsn_code_snapshot=gsnap["hsn_code_snapshot"],
            gst_percent_snapshot=Decimal(str(gsnap["gst_percent_snapshot"])),
            taxable_value_inr=Decimal(str(gsnap["taxable_value_inr"])),
            gst_amount_inr=Decimal(str(gsnap["gst_amount_inr"])),
            cgst_inr=Decimal(str(gsnap["cgst_inr"])),
            sgst_inr=Decimal(str(gsnap["sgst_inr"])),
            igst_inr=Decimal(str(gsnap["igst_inr"])),
        )
        db.add(oi)
        created_order_items.append(oi)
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

    if coupon_obj and applied_coupon_pct is not None:
        coupon_obj.redemptions_count += 1
        db.add(
            CouponRedemption(
                coupon_id=coupon_obj.id,
                user_id=customer.id,
                order_id=order.id,
                applied_percent=applied_coupon_pct,
                discount_inr=discount_inr,
            )
        )

    # Convert active stock holds owned by this customer
    for own_res in db.execute(
        select(InventoryReservation).where(
            InventoryReservation.user_id == customer.id,
            InventoryReservation.status == "active",
        )
    ).scalars():
        own_res.status = "converted"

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
            location="Order Received",
            changed_by_user_id=customer.id,
        )
    )

    create_order_placed_notification(db, order, created_order_items, store_settings)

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
    if not is_admin:
        window_end = ensure_utc(order.created_at) + timedelta(hours=24)
        if utcnow() > window_end:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="24-hour cancellation window has expired. Order cancellation is locked.",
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

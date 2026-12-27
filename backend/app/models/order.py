"""Customer addresses, shopping carts, orders, payments, and order status history models."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.crypto_types import ProtectedJSON, ProtectedText
from app.core.database import Base, utcnow

try:
    from sqlalchemy.dialects.postgresql import JSONB

    JSONType = JSON().with_variant(JSONB(), "postgresql")
except ImportError:
    JSONType = JSON()


class Address(Base):
    """Customer saved delivery address."""

    __tablename__ = "addresses"
    __table_args__ = (Index("ix_addresses_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    recipient_name: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    mobile_number: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    address_line1: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    address_line2: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    landmark: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False, default="Karnataka")
    postal_code: Mapped[str] = mapped_column(String(10), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user: Mapped["User"] = relationship(back_populates="addresses")  # type: ignore[name-defined]


class Cart(Base):
    """Persistent shopping cart owned by a customer."""

    __tablename__ = "carts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user: Mapped["User"] = relationship(back_populates="cart")  # type: ignore[name-defined]
    items: Mapped[List["CartItem"]] = relationship(
        back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(Base):
    """Individual SKU line item in a shopping cart."""

    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_cart_items_qty_pos"),
        UniqueConstraint("cart_id", "product_id", name="uq_cart_items_cart_product"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cart_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("carts.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    cart: Mapped["Cart"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()  # type: ignore[name-defined]


class Order(Base):
    """Placed customer order with immutable financial & address snapshots."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("subtotal_inr >= 0", name="ck_orders_subtotal_nonneg"),
        CheckConstraint("discount_inr >= 0", name="ck_orders_discount_nonneg"),
        CheckConstraint("shipping_charge_inr >= 0", name="ck_orders_shipping_nonneg"),
        CheckConstraint("total_inr >= 0", name="ck_orders_total_nonneg"),
        CheckConstraint(
            "status IN ('order_placed', 'order_confirmed', 'processing', 'shipped', 'out_for_delivery', 'delivered', 'cancelled')",
            name="ck_orders_status_valid",
        ),
        CheckConstraint(
            "payment_method IN ('cod', 'upi_manual', 'gateway')",
            name="ck_orders_payment_method_valid",
        ),
        CheckConstraint(
            "payment_status IN ('pending_collection', 'verification_pending', 'paid', 'failed', 'refunded')",
            name="ck_orders_payment_status_valid",
        ),
        Index("ix_orders_order_number", "order_number"),
        Index("ix_orders_user_id", "user_id"),
        Index("ix_orders_status", "status"),
        Index("ix_orders_created_at", "created_at"),
        Index("ix_orders_status_created", "status", "created_at"),
        Index("ix_orders_user_created", "user_id", "created_at"),
        Index("ix_orders_assigned_delivery", "assigned_delivery_user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    customer_name_snapshot: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    customer_email_snapshot: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    customer_mobile_snapshot: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    shipping_address_snapshot: Mapped[Dict[str, Any]] = mapped_column(ProtectedJSON, nullable=False)
    subtotal_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    discount_inr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    coupon_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    coupon_discount_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    shipping_charge_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # Immutable GST & tax invoice snapshot
    invoice_number: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    gst_enabled_snapshot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    gstin_snapshot: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    gst_price_mode_snapshot: Mapped[str] = mapped_column(String(16), nullable=False, default="inclusive")
    gst_place_of_supply: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    taxable_value_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    cgst_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    sgst_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    igst_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    total_gst_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    # Razorpay payment gateway fields
    razorpay_order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    razorpay_payment_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    razorpay_signature: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    razorpay_refund_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    # Shiprocket shipping integration fields
    shiprocket_order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    shiprocket_shipment_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    shiprocket_awb_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    shiprocket_courier_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    shiprocket_tracking_status: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    shiprocket_tracking_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="order_placed")
    tracking_stage: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    tracking_location: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    expected_delivery_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    gps_latitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7), nullable=True)
    gps_longitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7), nullable=True)
    gps_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    assigned_delivery_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    delivery_otp_encrypted: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    delivery_otp_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    delivery_otp_generated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivery_otp_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivery_otp_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    delivery_override_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cancelled_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user: Mapped["User"] = relationship(  # type: ignore[name-defined]
        back_populates="orders", foreign_keys=[user_id]
    )
    items: Mapped[List["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    payments: Mapped[List["Payment"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    status_history: Mapped[List["OrderStatusHistory"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderStatusHistory.created_at",
    )


class OrderItem(Base):
    """Line item belonging to an order with price/name snapshot."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("unit_price_inr >= 0", name="ck_order_items_price_nonneg"),
        CheckConstraint("quantity > 0", name="ck_order_items_qty_pos"),
        CheckConstraint("line_total_inr >= 0", name="ck_order_items_total_nonneg"),
        Index("ix_order_items_order_id", "order_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    product_name_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    weight_grams_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    original_unit_price_inr: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    unit_price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit_cost_inr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    hsn_code_snapshot: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    gst_percent_snapshot: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    taxable_value_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    gst_amount_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    cgst_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    sgst_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    igst_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))

    order: Mapped["Order"] = relationship(back_populates="items")


class Payment(Base):
    """Payment record linked to an order (never stores card/CVV/bank PIN data)."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_inr >= 0", name="ck_payments_amount_nonneg"),
        Index("ix_payments_order_id", "order_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    method: Mapped[str] = mapped_column(String(30), nullable=False)
    amount_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    verified_by_admin_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    order: Mapped["Order"] = relationship(back_populates="payments")


class OrderStatusHistory(Base):
    """Audit timeline of every delivery status transition."""

    __tablename__ = "order_status_history"
    __table_args__ = (Index("ix_order_status_history_order_id", "order_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    changed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    order: Mapped["Order"] = relationship(back_populates="status_history")


class InventoryReservation(Base):
    """Time-limited (10-15 min) checkout hold preventing concurrent low-stock overselling."""

    __tablename__ = "inventory_reservations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_inv_res_qty_pos"),
        CheckConstraint(
            "status IN ('active', 'converted', 'released', 'expired')",
            name="ck_inv_res_status_valid",
        ),
        Index("ix_inv_res_product_status_exp", "product_id", "status", "expires_at"),
        Index("ix_inv_res_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class Coupon(Base):
    """Admin-managed promo/festival coupon code with member caps and single-use rules."""

    __tablename__ = "coupons"
    __table_args__ = (
        CheckConstraint("discount_mode IN ('fixed', 'lucky_range')", name="ck_coupons_mode_valid"),
        CheckConstraint("discount_percent >= 0 AND discount_percent <= 90", name="ck_coupons_disc_range"),
        CheckConstraint("lucky_min_percent >= 0 AND lucky_min_percent <= 90", name="ck_coupons_lucky_min"),
        CheckConstraint("lucky_max_percent >= 0 AND lucky_max_percent <= 90", name="ck_coupons_lucky_max"),
        CheckConstraint("min_order_inr >= 0", name="ck_coupons_min_order_nonneg"),
        CheckConstraint("redemptions_count >= 0", name="ck_coupons_redemptions_nonneg"),
        Index("ix_coupons_code", "code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    discount_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="fixed")
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("10.00"))
    lucky_min_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("10.00"))
    lucky_max_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("15.00"))
    min_order_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    max_redemptions: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    redemptions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    single_use_per_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_promoted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    valid_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class CouponRedemption(Base):
    """Tracks per-user coupon redemptions so single-use & member limits cannot be bypassed."""

    __tablename__ = "coupon_redemptions"
    __table_args__ = (
        Index("ix_coupon_redemptions_coupon_user", "coupon_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    coupon_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("coupons.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    applied_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    discount_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    redeemed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class CustomerPaymentPreference(Base):
    """Non-sensitive saved customer payment preferences (method & UPI VPA only; no card/CVV/bank PIN)."""

    __tablename__ = "customer_payment_preferences"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    preferred_method: Mapped[str] = mapped_column(String(30), nullable=False, default="cod")
    saved_upi_vpa: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

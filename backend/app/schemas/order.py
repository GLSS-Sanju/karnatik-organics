"""Cart, checkout, order tracking, and admin order fulfillment schemas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app.core.security import sanitize_text
from app.schemas.auth import AddressIn


class CartItemAddIn(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=50)


class CartItemUpdateIn(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartSyncIn(BaseModel):
    items: List[CartItemAddIn] = Field(max_length=50)


class CartItemOut(BaseModel):
    product_id: uuid.UUID
    slug: str
    name: str
    weight_grams: int
    original_unit_price_inr: Decimal
    discount_percent: Decimal = Decimal("0.00")
    unit_price_inr: Decimal
    quantity: int
    line_total_inr: Decimal
    available_quantity: int
    effective_available_quantity: int
    reserved_by_others: int = 0
    stock_status: str
    primary_image: Optional[str] = None


class CartOut(BaseModel):
    items: List[CartItemOut]
    item_count: int
    subtotal_inr: Decimal
    shipping_charge_inr: Decimal
    free_shipping_threshold_inr: Decimal
    total_inr: Decimal
    gst_enabled: bool = False
    gst_price_mode: str = "inclusive"
    taxable_value_inr: Decimal = Decimal("0.00")
    cgst_inr: Decimal = Decimal("0.00")
    sgst_inr: Decimal = Decimal("0.00")
    igst_inr: Decimal = Decimal("0.00")
    total_gst_inr: Decimal = Decimal("0.00")
    active_hold_expires_at: Optional[datetime] = None


class CheckoutIn(BaseModel):
    address_id: Optional[uuid.UUID] = None
    new_address: Optional[AddressIn] = None
    save_new_address: bool = True
    payment_method: str = Field(pattern="^(cod|upi_manual|gateway)$")
    upi_reference_id: Optional[str] = Field(default=None, max_length=120)
    customer_notes: Optional[str] = Field(default=None, max_length=500)
    coupon_code: Optional[str] = Field(default=None, max_length=40)
    gps_latitude: Optional[Decimal] = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    gps_longitude: Optional[Decimal] = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    gps_verified: bool = False

    @field_validator("upi_reference_id", "customer_notes", "coupon_code")
    @classmethod
    def clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class OrderItemOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name_snapshot: str
    weight_grams_snapshot: int
    original_unit_price_inr: Optional[Decimal] = None
    unit_price_inr: Decimal
    quantity: int
    line_total_inr: Decimal
    hsn_code_snapshot: Optional[str] = None
    gst_percent_snapshot: Decimal = Decimal("0.00")
    taxable_value_inr: Decimal = Decimal("0.00")
    gst_amount_inr: Decimal = Decimal("0.00")
    cgst_inr: Decimal = Decimal("0.00")
    sgst_inr: Decimal = Decimal("0.00")
    igst_inr: Decimal = Decimal("0.00")


class PaymentOut(BaseModel):
    id: uuid.UUID
    method: str
    amount_inr: Decimal
    status: str
    reference_id: Optional[str] = None
    verified_at: Optional[datetime] = None
    created_at: datetime


class OrderStatusHistoryOut(BaseModel):
    id: uuid.UUID
    status: str
    note: Optional[str] = None
    location: Optional[str] = None
    created_at: datetime


class OrderSummaryOut(BaseModel):
    id: uuid.UUID
    order_number: str
    customer_name_snapshot: str
    customer_email_snapshot: str
    customer_mobile_snapshot: str
    subtotal_inr: Decimal
    discount_inr: Decimal = Decimal("0.00")
    coupon_code: Optional[str] = None
    coupon_discount_percent: Optional[Decimal] = None
    shipping_charge_inr: Decimal
    total_inr: Decimal
    invoice_number: Optional[str] = None
    gst_enabled_snapshot: bool = False
    gstin_snapshot: str = ""
    gst_price_mode_snapshot: str = "inclusive"
    gst_place_of_supply: str = ""
    taxable_value_inr: Decimal = Decimal("0.00")
    cgst_inr: Decimal = Decimal("0.00")
    sgst_inr: Decimal = Decimal("0.00")
    igst_inr: Decimal = Decimal("0.00")
    total_gst_inr: Decimal = Decimal("0.00")
    razorpay_order_id: Optional[str] = None
    razorpay_payment_id: Optional[str] = None
    razorpay_refund_id: Optional[str] = None
    shiprocket_order_id: Optional[str] = None
    shiprocket_shipment_id: Optional[str] = None
    shiprocket_awb_code: Optional[str] = None
    shiprocket_courier_name: Optional[str] = None
    shiprocket_tracking_status: Optional[str] = None
    shiprocket_tracking_url: Optional[str] = None
    status: str
    tracking_stage: Optional[str] = None
    tracking_location: Optional[str] = None
    expected_delivery_date: Optional[datetime] = None
    confirmed_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    gps_verified: bool = False
    assigned_delivery_user_id: Optional[uuid.UUID] = None
    delivery_otp_ready: bool = False
    delivery_otp_verified_at: Optional[datetime] = None
    delivery_override_reason: Optional[str] = None
    customer_delivery_otp: Optional[str] = None
    payment_method: str
    payment_status: str
    item_count: int
    can_cancel: bool = False
    cancel_locked_reason: Optional[str] = None
    cancel_window_expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class OrderDetailOut(OrderSummaryOut):
    shipping_address_snapshot: Dict[str, Any]
    customer_notes: Optional[str] = None
    cancelled_reason: Optional[str] = None
    gps_latitude: Optional[Decimal] = None
    gps_longitude: Optional[Decimal] = None
    items: List[OrderItemOut]
    payments: List[PaymentOut]
    status_history: List[OrderStatusHistoryOut]


class CancelOrderIn(BaseModel):
    reason: Optional[str] = Field(default="Cancelled by customer", max_length=255)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class AdminOrderStatusUpdateIn(BaseModel):
    status: str = Field(
        pattern="^(order_confirmed|processing|shipped|out_for_delivery|delivered|cancelled)$"
    )
    note: Optional[str] = Field(default=None, max_length=300)
    expected_delivery_date: Optional[datetime] = None
    tracking_stage: Optional[str] = Field(default=None, max_length=60)
    tracking_location: Optional[str] = Field(default=None, max_length=200)
    delivery_otp: Optional[str] = Field(default=None, min_length=6, max_length=8)
    override_reason: Optional[str] = Field(default=None, max_length=255)

    @field_validator("note", "tracking_stage", "tracking_location", "override_reason")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class DeliveryOtpVerifyIn(BaseModel):
    otp: str = Field(min_length=6, max_length=8)
    note: Optional[str] = Field(default=None, max_length=300)
    location: Optional[str] = Field(default="Customer Doorstep", max_length=200)

    @field_validator("note", "location")
    @classmethod
    def clean_deliv_text(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class DeliveryAssignIn(BaseModel):
    delivery_user_id: Optional[uuid.UUID] = None
    generate_otp: bool = True


class DeliveryAgentOut(BaseModel):
    id: uuid.UUID
    display_name: str
    username: Optional[str] = None
    role: str


class AdminPaymentUpdateIn(BaseModel):
    payment_status: str = Field(pattern="^(pending_collection|verification_pending|paid|failed|refunded)$")
    reference_id: Optional[str] = Field(default=None, max_length=120)

    @field_validator("reference_id")
    @classmethod
    def clean_ref(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class ReservationHoldOut(BaseModel):
    hold_minutes: int
    expires_at: datetime
    reserved_items: List[Dict[str, Any]]


class CouponValidateIn(BaseModel):
    code: str = Field(min_length=2, max_length=40)


class CouponValidateOut(BaseModel):
    code: str
    description: str
    discount_mode: str
    applied_percent: Decimal
    discount_inr: Decimal
    subtotal_inr: Decimal
    shipping_charge_inr: Decimal
    total_inr: Decimal
    slots_remaining: Optional[int] = None


class LocationVerifyIn(BaseModel):
    postal_code: str = Field(min_length=6, max_length=10)
    state: str = Field(default="Karnataka", max_length=100)
    city: str = Field(default="", max_length=120)
    address_line1: str = Field(default="", max_length=255)
    address_line2: str = Field(default="", max_length=255)
    landmark: str = Field(default="", max_length=255)
    gps_latitude: Optional[Decimal] = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    gps_longitude: Optional[Decimal] = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))


class LocationVerifyOut(BaseModel):
    serviceable: bool
    gps_verified: bool
    region_label: str
    message: str
    match_status: str = "pin_only"
    can_confirm: bool = True
    pin_match: Optional[bool] = None
    city_match: Optional[bool] = None
    road_area_match: Optional[bool] = None
    similarity_score: int = 0
    map_source: str = "pin_only"
    map_address: Optional[str] = None
    map_road: Optional[str] = None
    map_city: Optional[str] = None
    map_postal_code: Optional[str] = None
    match_reasons: List[str] = Field(default_factory=list)
    google_maps_url: Optional[str] = None
    google_maps_embed_url: Optional[str] = None

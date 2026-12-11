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
    unit_price_inr: Decimal
    quantity: int
    line_total_inr: Decimal
    available_quantity: int
    stock_status: str
    primary_image: Optional[str] = None


class CartOut(BaseModel):
    items: List[CartItemOut]
    item_count: int
    subtotal_inr: Decimal
    shipping_charge_inr: Decimal
    free_shipping_threshold_inr: Decimal
    total_inr: Decimal


class CheckoutIn(BaseModel):
    address_id: Optional[uuid.UUID] = None
    new_address: Optional[AddressIn] = None
    save_new_address: bool = True
    payment_method: str = Field(pattern="^(cod|upi_manual|gateway)$")
    upi_reference_id: Optional[str] = Field(default=None, max_length=120)
    customer_notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("upi_reference_id", "customer_notes")
    @classmethod
    def clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class OrderItemOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name_snapshot: str
    weight_grams_snapshot: int
    unit_price_inr: Decimal
    quantity: int
    line_total_inr: Decimal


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
    created_at: datetime


class OrderSummaryOut(BaseModel):
    id: uuid.UUID
    order_number: str
    customer_name_snapshot: str
    customer_email_snapshot: str
    customer_mobile_snapshot: str
    subtotal_inr: Decimal
    shipping_charge_inr: Decimal
    total_inr: Decimal
    status: str
    payment_method: str
    payment_status: str
    item_count: int
    created_at: datetime
    updated_at: datetime


class OrderDetailOut(OrderSummaryOut):
    shipping_address_snapshot: Dict[str, Any]
    customer_notes: Optional[str] = None
    cancelled_reason: Optional[str] = None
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

    @field_validator("note")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class AdminPaymentUpdateIn(BaseModel):
    payment_status: str = Field(pattern="^(pending_collection|verification_pending|paid|failed|refunded)$")
    reference_id: Optional[str] = Field(default=None, max_length=120)

    @field_validator("reference_id")
    @classmethod
    def clean_ref(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None

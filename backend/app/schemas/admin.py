"""Admin console, dashboard KPI, reports, store settings, and public inquiry schemas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

from app.core.security import normalize_email_address, sanitize_text
from app.schemas.order import OrderSummaryOut


class PublicStoreInfoOut(BaseModel):
    business_name: str
    business_email: str
    business_phone: str
    whatsapp_number: str
    business_address: str
    shipping_fee_inr: Decimal
    free_shipping_threshold_inr: Decimal
    cod_enabled: bool
    upi_manual_enabled: bool
    upi_vpa: str
    upi_payee_name: str
    newsletter_enabled: bool
    google_maps_embed_url: str
    payment_gateway_enabled: bool


class StoreSettingsUpdateIn(BaseModel):
    business_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    business_email: Optional[str] = Field(default=None, max_length=255)
    business_phone: Optional[str] = Field(default=None, max_length=30)
    whatsapp_number: Optional[str] = Field(default=None, max_length=30)
    business_address: Optional[str] = Field(default=None, max_length=1000)
    shipping_fee_inr: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("10000.00"))
    free_shipping_threshold_inr: Optional[Decimal] = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("100000.00")
    )
    cod_enabled: Optional[bool] = None
    upi_manual_enabled: Optional[bool] = None
    upi_vpa: Optional[str] = Field(default=None, max_length=120)
    upi_payee_name: Optional[str] = Field(default=None, max_length=120)
    newsletter_enabled: Optional[bool] = None
    google_maps_embed_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator(
        "business_name",
        "business_email",
        "business_phone",
        "whatsapp_number",
        "business_address",
        "upi_vpa",
        "upi_payee_name",
    )
    @classmethod
    def clean_opt_text(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None

    @field_validator("google_maps_embed_url")
    @classmethod
    def validate_maps_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return ""
        parsed = urlparse(cleaned)
        host = (parsed.hostname or "").lower()
        if (
            parsed.scheme != "https"
            or host not in {"www.google.com", "maps.google.com"}
            or not parsed.path.startswith("/maps")
        ):
            raise ValueError(
                "Google Maps embed URL must be an https://www.google.com/maps/... URL."
            )
        return cleaned


class ContactMessageIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=254)
    phone: Optional[str] = Field(default=None, max_length=20)
    subject: str = Field(min_length=3, max_length=160)
    message: str = Field(min_length=10, max_length=3000)

    @field_validator("name", "subject", "message")
    @classmethod
    def clean_fields(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("email")
    @classmethod
    def norm_email(cls, v: str) -> str:
        return normalize_email_address(v)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class NewsletterSubscribeIn(BaseModel):
    email: str = Field(min_length=5, max_length=254)

    @field_validator("email")
    @classmethod
    def norm_email(cls, v: str) -> str:
        return normalize_email_address(v)


class AdminCustomerSummaryOut(BaseModel):
    """Strictly sanitized customer record for admin view — NEVER contains passwords or tokens."""

    id: uuid.UUID
    full_name: str
    email: str
    mobile_number: str
    is_active: bool
    created_at: datetime
    total_orders: int
    total_spent_inr: Decimal


class AdminCustomerDetailOut(AdminCustomerSummaryOut):
    orders: List[OrderSummaryOut]


class CustomerStatusUpdateIn(BaseModel):
    is_active: bool
    reason: Optional[str] = Field(default=None, max_length=255)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class LowStockAlertOut(BaseModel):
    product_id: uuid.UUID
    sku: str
    name: str
    available_quantity: int
    low_stock_threshold: int
    stock_status: str


class SalesPointOut(BaseModel):
    period: str
    orders_count: int
    revenue_inr: Decimal


class ProductSalesOut(BaseModel):
    product_id: uuid.UUID
    product_name: str
    units_sold: int
    revenue_inr: Decimal


class DashboardOut(BaseModel):
    total_customers: int
    total_orders: int
    total_products: int
    total_revenue_inr: Decimal
    pending_orders: int
    completed_orders: int
    cancelled_orders: int
    low_stock_count: int
    low_stock_products: List[LowStockAlertOut]
    recent_orders: List[OrderSummaryOut]
    sales_overview: List[SalesPointOut]


class SalesReportOut(BaseModel):
    period_type: str
    total_orders: int
    total_revenue_inr: Decimal
    status_breakdown: Dict[str, int]
    time_series: List[SalesPointOut]
    product_sales: List[ProductSalesOut]
    best_selling_products: List[ProductSalesOut]


class AuditLogOut(BaseModel):
    id: uuid.UUID
    actor_user_id: Optional[uuid.UUID] = None
    actor_role: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime


class AdminReviewOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    reviewer_name: str
    rating: int
    title: Optional[str] = None
    comment: str
    is_approved: bool
    created_at: datetime


class ReviewModerationIn(BaseModel):
    is_approved: bool

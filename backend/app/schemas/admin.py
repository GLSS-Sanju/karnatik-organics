"""Admin console, dashboard KPI, reports, store settings, and public inquiry schemas."""

import re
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
    tagline: str = "Feel the real. Be the real."
    logo_url: Optional[str] = None
    previous_logo_url: Optional[str] = None
    favicon_url: Optional[str] = None
    og_image_url: Optional[str] = None
    brand_primary_hex: str = "#9C2220"
    brand_hover_hex: str = "#7E1B19"
    branding_version: int = 1
    gst_enabled: bool = False
    gstin: str = ""
    business_state: str = "Karnataka"
    default_gst_percent: Decimal = Decimal("18.00")
    gst_price_mode: str = "inclusive"
    invoice_prefix: str = "KO-INV"
    our_story_heading: Optional[str] = None
    our_story_body: Optional[str] = None
    our_story_mission: Optional[str] = None
    our_story_vision: Optional[str] = None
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
    reservation_hold_minutes: int = 15
    crm_reminder_min_days: int = 10
    crm_reminder_max_days: int = 25
    ntfy_topic_url: str = ""
    promo_banner_enabled: bool = False
    promo_banner_text: str = ""
    promo_offer_percent: Decimal = Decimal("0.00")
    promo_offer_code: str = ""
    promo_starts_at: Optional[datetime] = None
    promo_ends_at: Optional[datetime] = None
    promo_offer_live: bool = False
    support_hours: str = "Mon–Sat, 9:30 AM – 6:30 PM IST"
    support_notes: str = ""


class StoreSettingsUpdateIn(BaseModel):
    business_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    tagline: Optional[str] = Field(default=None, max_length=160)
    brand_primary_hex: Optional[str] = Field(default=None, max_length=7)
    brand_hover_hex: Optional[str] = Field(default=None, max_length=7)
    gst_enabled: Optional[bool] = None
    gstin: Optional[str] = Field(default=None, max_length=20)
    business_state: Optional[str] = Field(default=None, max_length=100)
    default_gst_percent: Optional[Decimal] = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("28.00")
    )
    gst_price_mode: Optional[str] = Field(default=None, pattern="^(inclusive|exclusive)$")
    invoice_prefix: Optional[str] = Field(default=None, max_length=16)
    our_story_heading: Optional[str] = Field(default=None, max_length=200)
    our_story_body: Optional[str] = Field(default=None, max_length=5000)
    our_story_mission: Optional[str] = Field(default=None, max_length=2000)
    our_story_vision: Optional[str] = Field(default=None, max_length=2000)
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
    reservation_hold_minutes: Optional[int] = Field(default=None, ge=5, le=60)
    crm_reminder_min_days: Optional[int] = Field(default=None, ge=1, le=24)
    crm_reminder_max_days: Optional[int] = Field(default=None, ge=2, le=90)
    ntfy_topic_url: Optional[str] = Field(default=None, max_length=300)
    promo_banner_enabled: Optional[bool] = None
    promo_banner_text: Optional[str] = Field(default=None, max_length=255)
    promo_offer_percent: Optional[Decimal] = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("90.00")
    )
    promo_offer_code: Optional[str] = Field(default=None, max_length=40)
    promo_starts_at: Optional[datetime] = None
    promo_ends_at: Optional[datetime] = None
    support_hours: Optional[str] = Field(default=None, max_length=120)
    support_notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator(
        "business_name",
        "tagline",
        "our_story_heading",
        "our_story_body",
        "our_story_mission",
        "our_story_vision",
        "business_email",
        "business_phone",
        "whatsapp_number",
        "business_address",
        "upi_vpa",
        "upi_payee_name",
        "promo_banner_text",
        "support_hours",
        "support_notes",
    )
    @classmethod
    def clean_opt_text(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None

    @field_validator("gstin")
    @classmethod
    def validate_gstin_field(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().upper()
        if cleaned and not re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", cleaned):
            raise ValueError("Invalid GSTIN format (expected 15-character Indian GSTIN).")
        return cleaned

    @field_validator("invoice_prefix")
    @classmethod
    def clean_invoice_prefix(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = re.sub(r"[^A-Za-z0-9-]", "", v.strip().upper())[:16]
        return cleaned or "KO-INV"

    @field_validator("brand_primary_hex", "brand_hover_hex")
    @classmethod
    def validate_brand_hex(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().upper()
        if not re.match(r"^#[0-9A-F]{6}$", cleaned):
            raise ValueError("Colour must be a valid 6-digit hex code like #9C2220.")
        return cleaned

    @field_validator("promo_offer_code")
    @classmethod
    def clean_promo_code(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return re.sub(r"[^A-Za-z0-9_-]", "", v.strip().upper())

    @field_validator("ntfy_topic_url")
    @classmethod
    def validate_ntfy_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return ""
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"https", "http"} or not parsed.netloc:
            raise ValueError("ntfy URL must be a valid http(s) URL (e.g. https://ntfy.sh/your-topic).")
        return cleaned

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
    confirmed_orders: int = 0
    gross_sales_inr: Decimal = Decimal("0.00")
    total_discounts_inr: Decimal = Decimal("0.00")
    total_cost_inr: Decimal = Decimal("0.00")
    total_invested_inr: Decimal = Decimal("0.00")
    inventory_cost_value_inr: Decimal = Decimal("0.00")
    investment_net_balance_inr: Decimal = Decimal("0.00")
    shipping_collected_inr: Decimal = Decimal("0.00")
    net_profit_inr: Decimal = Decimal("0.00")
    net_loss_inr: Decimal = Decimal("0.00")
    unread_notifications_count: int = 0
    due_crm_count: int = 0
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


class AdminNotificationOut(BaseModel):
    id: uuid.UUID
    order_id: Optional[uuid.UUID] = None
    notification_type: str
    title: str
    message: str
    customer_name: Optional[str] = None
    customer_mobile: Optional[str] = None
    soap_count: int
    items_summary: Optional[str] = None
    is_read: bool
    created_at: datetime
    read_at: Optional[datetime] = None


class CustomerNotificationOut(BaseModel):
    id: uuid.UUID
    order_id: Optional[uuid.UUID] = None
    title: str
    message: str
    is_read: bool
    created_at: datetime


class CrmFollowupOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    user_id: uuid.UUID
    customer_name: str
    customer_mobile: str
    soaps_summary: str
    total_soaps: int
    reminder_1_due_at: datetime
    reminder_2_due_at: datetime
    reminder_1_notified_at: Optional[datetime] = None
    reminder_2_notified_at: Optional[datetime] = None
    status: str
    admin_notes: Optional[str] = None
    last_contacted_at: Optional[datetime] = None
    created_at: datetime
    is_due_now: bool


class CrmFollowupUpdateIn(BaseModel):
    status: str = Field(pattern="^(pending|contacted|completed|dismissed)$")
    admin_notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("admin_notes")
    @classmethod
    def clean_crm_note(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None


class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    description: str = Field(default="", max_length=255)
    discount_mode: str = Field(default="fixed", pattern="^(fixed|lucky_range)$")
    discount_percent: Decimal = Field(default=Decimal("10.00"), ge=Decimal("1.00"), le=Decimal("90.00"))
    lucky_min_percent: Decimal = Field(default=Decimal("10.00"), ge=Decimal("1.00"), le=Decimal("90.00"))
    lucky_max_percent: Decimal = Field(default=Decimal("15.00"), ge=Decimal("1.00"), le=Decimal("90.00"))
    min_order_inr: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("100000.00"))
    max_redemptions: Optional[int] = Field(default=None, ge=1, le=100000)
    single_use_per_user: bool = True
    is_promoted: bool = False
    is_active: bool = True
    valid_until: Optional[datetime] = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9_-]", "", v.strip().upper())
        if len(cleaned) < 3:
            raise ValueError("Coupon code must be at least 3 alphanumeric characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str) -> str:
        return sanitize_text(v)


class CouponUpdateIn(BaseModel):
    description: Optional[str] = Field(default=None, max_length=255)
    discount_percent: Optional[Decimal] = Field(default=None, ge=Decimal("1.00"), le=Decimal("90.00"))
    max_redemptions: Optional[int] = Field(default=None, ge=1, le=100000)
    single_use_per_user: Optional[bool] = None
    is_promoted: Optional[bool] = None
    is_active: Optional[bool] = None
    valid_until: Optional[datetime] = None


class CouponOut(BaseModel):
    id: uuid.UUID
    code: str
    description: str
    discount_mode: str
    discount_percent: Decimal
    lucky_min_percent: Decimal
    lucky_max_percent: Decimal
    min_order_inr: Decimal
    max_redemptions: Optional[int] = None
    redemptions_count: int
    slots_remaining: Optional[int] = None
    single_use_per_user: bool
    is_promoted: bool
    is_active: bool
    valid_from: datetime
    valid_until: Optional[datetime] = None
    created_at: datetime


class PromotedOfferOut(BaseModel):
    id: uuid.UUID
    description: str
    discount_mode: str
    discount_percent: Decimal
    lucky_min_percent: Decimal
    lucky_max_percent: Decimal
    min_order_inr: Decimal
    slots_remaining: Optional[int] = None
    single_use_per_user: bool
    valid_until: Optional[datetime] = None


class InvestmentIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    category: str = Field(
        default="raw_materials",
        pattern="^(raw_materials|packaging|equipment|marketing|operations|other)$",
    )
    amount_inr: Decimal = Field(gt=Decimal("0.00"), le=Decimal("100000000.00"))
    notes: Optional[str] = Field(default=None, max_length=500)
    invested_at: Optional[datetime] = None

    @field_validator("title", "notes")
    @classmethod
    def clean_inv_text(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None


class InvestmentOut(BaseModel):
    id: uuid.UUID
    title: str
    category: str
    amount_inr: Decimal
    notes: Optional[str] = None
    invested_at: datetime
    created_at: datetime


class InvestmentSummaryOut(BaseModel):
    total_invested_inr: Decimal
    total_sales_inr: Decimal
    gross_sales_inr: Decimal
    cogs_sold_inr: Decimal
    inventory_cost_value_inr: Decimal
    net_profit_inr: Decimal
    net_loss_inr: Decimal
    investment_net_balance_inr: Decimal
    entries: List[InvestmentOut]


class DataResetIn(BaseModel):
    scope: str = Field(
        pattern="^(orders_and_logs|customers_and_orders|full_factory_wipe)$"
    )
    current_password: str = Field(min_length=1, max_length=128)
    totp_code: Optional[str] = Field(default=None, max_length=12)
    confirm_text: str = Field(min_length=4, max_length=40)


class DataResetOut(BaseModel):
    scope: str
    deleted_counts: Dict[str, int]
    message: str

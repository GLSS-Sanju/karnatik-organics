"""Security audit logs, contact messages, newsletter subscribers, and singleton store settings."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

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
    Text,
    Uuid,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto_types import ProtectedText
from app.core.database import Base, utcnow
from app.core.security import decrypt_pii, hash_lookup_key

try:
    from sqlalchemy.dialects.postgresql import JSONB

    JSONType = JSON().with_variant(JSONB(), "postgresql")
except ImportError:
    JSONType = JSON()


class AuditLog(Base):
    """Immutable administrative and security event log."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_actor_user_id", "actor_user_id"),
        Index("ix_audit_logs_action", "action"),
        Index("ix_audit_logs_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ContactMessage(Base):
    """Contact form submissions validated and stored locally."""

    __tablename__ = "contact_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    email: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    subject: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class NewsletterSubscriber(Base):
    """Optional newsletter subscriber list (active only when enabled by Admin)."""

    __tablename__ = "newsletter_subscribers"
    __table_args__ = (Index("ix_newsletter_subscribers_email_hash", "email_hash"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    email_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class StoreSettings(Base):
    """Singleton store configuration row editable via Admin Settings."""

    __tablename__ = "store_settings"
    __table_args__ = (CheckConstraint("id = 1", name="ck_store_settings_singleton"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1, autoincrement=False)
    business_name: Mapped[str] = mapped_column(String(150), nullable=False, default="Karnatik Organics")
    tagline: Mapped[str] = mapped_column(
        String(160), nullable=False, default="Feel the real. Be the real."
    )
    logo_url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True, default=None)
    previous_logo_url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True, default=None)
    favicon_url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True, default=None)
    og_image_url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True, default=None)
    brand_primary_hex: Mapped[str] = mapped_column(String(7), nullable=False, default="#9C2220")
    brand_hover_hex: Mapped[str] = mapped_column(String(7), nullable=False, default="#7E1B19")
    branding_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # GST & tax billing settings
    gst_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    gstin: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    business_state: Mapped[str] = mapped_column(String(100), nullable=False, default="Karnataka")
    default_gst_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("18.00")
    )
    gst_price_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="inclusive")
    invoice_prefix: Mapped[str] = mapped_column(String(16), nullable=False, default="KO-INV")
    # Editable Our Story / About page content
    our_story_heading: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, default=None)
    our_story_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)
    our_story_mission: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)
    our_story_vision: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)
    business_email: Mapped[str] = mapped_column(
        String(255), nullable=False, default="Karnatikorganics@gmail.com"
    )
    business_phone: Mapped[str] = mapped_column(String(30), nullable=False, default="+91-7899898719")
    whatsapp_number: Mapped[str] = mapped_column(String(30), nullable=False, default="+91-7899898719")
    business_address: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        default="118/119, Manohar Layout, Abbalagere 1st Hobli, Basavana Ganguru, Shivamogga, Karnataka 577204, India",
    )
    shipping_fee_inr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("60.00")
    )
    free_shipping_threshold_inr: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("799.00")
    )
    cod_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    upi_manual_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    upi_vpa: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    upi_payee_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Karnatik Organics")
    newsletter_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    google_maps_embed_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    reservation_hold_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    crm_reminder_min_days: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    crm_reminder_max_days: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    ntfy_topic_url: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    promo_banner_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    promo_banner_text: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    promo_offer_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    promo_offer_code: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    promo_starts_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    promo_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    support_hours: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Mon–Sat, 9:30 AM – 6:30 PM IST"
    )
    support_notes: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    # Homepage sections & media carousel settings
    home_banners_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    home_banner_autoplay_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    home_banner_show_arrows: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    home_banner_show_dots: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    home_ticker_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    home_ticker_direction: Mapped[str] = mapped_column(String(10), nullable=False, default="rtl")
    home_ticker_speed_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=28)
    home_ticker_separator: Mapped[str] = mapped_column(String(12), nullable=False, default="•")
    home_videos_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    home_video_visible_count: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    home_video_autoplay_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    # Automated monthly database backup settings (super_admin only)
    backup_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    backup_day_of_month: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    backup_recipient_email: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    backup_retention_count: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    backup_last_run_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class AdminNotification(Base):
    """Real-time admin notification center entries (orders, CRM reminders, low stock)."""

    __tablename__ = "admin_notifications"
    __table_args__ = (
        Index("ix_admin_notifications_is_read", "is_read"),
        Index("ix_admin_notifications_created_at", "created_at"),
        Index("ix_admin_notifications_read_created", "is_read", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=True
    )
    notification_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    customer_name: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    customer_mobile: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    soap_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    items_summary: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomerNotification(Base):
    """Customer-facing order confirmation, delivery date, tracking stage, and status alerts."""

    __tablename__ = "customer_notifications"
    __table_args__ = (Index("ix_customer_notifications_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class CrmFollowup(Base):
    """CRM two-stage follow-up reminder tracker (10 to 25 days post-order)."""

    __tablename__ = "crm_followups"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'contacted', 'completed', 'dismissed')",
            name="ck_crm_followups_status",
        ),
        Index("ix_crm_followups_due_1", "reminder_1_due_at"),
        Index("ix_crm_followups_due_2", "reminder_2_due_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    customer_name: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    customer_mobile: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    soaps_summary: Mapped[str] = mapped_column(String(500), nullable=False)
    total_soaps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reminder_1_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reminder_2_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reminder_1_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reminder_2_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    admin_notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    last_contacted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class InvestmentRecord(Base):
    """Super-admin ledger of capital invested into soaps, raw materials, packaging & operations."""

    __tablename__ = "investment_records"
    __table_args__ = (
        CheckConstraint("amount_inr > 0", name="ck_investments_amount_pos"),
        Index("ix_investment_records_invested_at", "invested_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="raw_materials")
    amount_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    invested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    recorded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


@event.listens_for(NewsletterSubscriber, "before_insert")
@event.listens_for(NewsletterSubscriber, "before_update")
def _sync_newsletter_email_hash(_mapper, _connection, target: NewsletterSubscriber) -> None:
    if target.email:
        plain = decrypt_pii(target.email) or ""
        target.email_hash = hash_lookup_key(plain, purpose="newsletter")

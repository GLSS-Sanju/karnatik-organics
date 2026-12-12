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
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class StoreSettings(Base):
    """Singleton store configuration row editable via Admin Settings."""

    __tablename__ = "store_settings"
    __table_args__ = (CheckConstraint("id = 1", name="ck_store_settings_singleton"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1, autoincrement=False)
    business_name: Mapped[str] = mapped_column(String(150), nullable=False, default="Karnatik Organics")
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


@event.listens_for(NewsletterSubscriber, "before_insert")
@event.listens_for(NewsletterSubscriber, "before_update")
def _sync_newsletter_email_hash(_mapper, _connection, target: NewsletterSubscriber) -> None:
    if target.email:
        plain = decrypt_pii(target.email) or ""
        target.email_hash = hash_lookup_key(plain, purpose="newsletter")

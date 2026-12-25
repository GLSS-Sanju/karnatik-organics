"""Homepage banner slider, scrolling ticker items, and auto-playing video row models."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow


class HomeBanner(Base):
    """Scheduled hero/homepage banner slide managed from /admin/banners."""

    __tablename__ = "home_banners"
    __table_args__ = (
        Index("ix_home_banners_active_order", "is_active", "display_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    heading: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    subtext: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)
    button_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    button_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    desktop_image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mobile_image_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    alt_text: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    starts_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class TickerItem(Base):
    """Scrolling storefront ticker item (text, live product, offer, or coupon reference)."""

    __tablename__ = "ticker_items"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('text', 'product', 'offer', 'coupon')",
            name="ck_ticker_items_type",
        ),
        Index("ix_ticker_items_active_order", "is_active", "display_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_type: Mapped[str] = mapped_column(String(20), nullable=False, default="text")
    label: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    link_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    coupon_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("coupons.id", ondelete="SET NULL"), nullable=True
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    starts_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    product = relationship("Product", lazy="joined")
    coupon = relationship("Coupon", lazy="joined")


class HomeVideo(Base):
    """Homepage auto-playing muted video row entry with background FFmpeg conversion state."""

    __tablename__ = "home_videos"
    __table_args__ = (
        CheckConstraint(
            "processing_status IN ('uploading', 'converting', 'ready', 'failed')",
            name="ck_home_videos_status",
        ),
        Index("ix_home_videos_active_status_order", "is_active", "processing_status", "display_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    source_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    webm_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    mp4_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    poster_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    custom_poster: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    processing_status: Mapped[str] = mapped_column(String(20), nullable=False, default="uploading")
    processing_error: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    product = relationship("Product", lazy="joined")

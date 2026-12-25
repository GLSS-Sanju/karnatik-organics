"""Custom page builder model (Elementor-style structured JSON sections, zero raw scripts)."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, utcnow


class CustomPage(Base):
    """Admin-authored page built from safe, validated structured section blocks."""

    __tablename__ = "custom_pages"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'published')",
            name="ck_custom_pages_status",
        ),
        Index(
            "ix_custom_pages_status_menu_order",
            "status",
            "show_in_menu",
            "menu_order",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")

    show_in_menu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    menu_label: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    menu_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    seo_title: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    seo_description: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)

    # JSON arrays of strictly validated section blocks (zero raw HTML/JS allowed)
    draft_blocks_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    published_blocks_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

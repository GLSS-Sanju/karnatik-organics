"""Festival theme model for admin-controlled seasonal storefront styling and effects."""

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
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, utcnow


class FestivalTheme(Base):
    """Scheduled or manually toggled seasonal festival theme and lightweight canvas effect."""

    __tablename__ = "festival_themes"
    __table_args__ = (
        CheckConstraint(
            "effect_type IN ("
            "'none', 'snow', 'diyas_sparkles', 'petals', 'colors_holi', "
            "'sugarcane_kolam', 'kites', 'tricolor', 'crescents_stars', 'lanterns'"
            ")",
            name="ck_festival_themes_effect_type",
        ),
        CheckConstraint(
            "effect_intensity IN ('low', 'medium', 'high')",
            name="ck_festival_themes_intensity",
        ),
        CheckConstraint(
            "corner_art IN ("
            "'none', 'kolam', 'diya', 'holly', 'tricolor_ribbon', "
            "'marigold', 'crescent', 'lotus', 'sugarcane', 'bell'"
            ")",
            name="ck_festival_themes_corner_art",
        ),
        Index(
            "ix_festival_themes_active_priority",
            "is_active",
            "priority",
            "starts_at",
            "ends_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    greeting_text: Mapped[str] = mapped_column(String(240), nullable=False, default="")

    starts_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    primary_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#9C2220")
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#C6A65B")
    surface_tint: Mapped[str] = mapped_column(String(7), nullable=False, default="#F8F5EB")
    banner_bg_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#9C2220")
    banner_text_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#FFFDF6")

    effect_type: Mapped[str] = mapped_column(String(30), nullable=False, default="none")
    effect_intensity: Mapped[str] = mapped_column(String(12), nullable=False, default="medium")
    snow_pile_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    corner_art: Mapped[str] = mapped_column(String(30), nullable=False, default="none")

    banner_image_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    offer_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    offer_link: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

"""Lucky Draw Spin Wheel configuration, slices, and server-side draw history models."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow


class SpinWheelConfig(Base):
    """Singleton configuration row for the admin-controlled Lucky Draw Spin Wheel."""

    __tablename__ = "spin_wheel_config"
    __table_args__ = (CheckConstraint("id = 1", name="ck_spin_wheel_config_singleton"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1, autoincrement=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="Spin & Win")
    subtitle: Mapped[str] = mapped_column(
        String(240),
        nullable=False,
        default="Try your luck for exclusive rewards saved directly to your account!",
    )
    max_spins_per_customer: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class SpinWheelSlice(Base):
    """Individual wheel slice (min 4, max 15 active slices enforced by API)."""

    __tablename__ = "spin_wheel_slices"
    __table_args__ = (
        CheckConstraint(
            "prize_type IN ('percent_off', 'free_item', 'better_luck')",
            name="ck_spin_wheel_slices_prize_type",
        ),
        Index("ix_spin_wheel_slices_order", "display_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    prize_type: Mapped[str] = mapped_column(String(20), nullable=False, default="better_luck")
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    reward_note: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    color_hex: Mapped[str] = mapped_column(String(7), nullable=False, default="#183D27")
    weight: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class SpinWheelEntry(Base):
    """Immutable server-decided spin result attached to a customer account."""

    __tablename__ = "spin_wheel_entries"
    __table_args__ = (
        Index("ix_spin_wheel_entries_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    slice_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("spin_wheel_slices.id", ondelete="SET NULL"), nullable=True
    )
    prize_label: Mapped[str] = mapped_column(String(80), nullable=False)
    prize_type: Mapped[str] = mapped_column(String(20), nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    reward_note: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    is_redeemed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", lazy="joined")

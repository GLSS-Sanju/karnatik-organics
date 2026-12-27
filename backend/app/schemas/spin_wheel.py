"""Pydantic schemas for admin-managed Lucky Draw Spin Wheel (4-15 slices, server-side draw)."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import sanitize_text

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class SpinWheelSliceIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    prize_type: Literal["percent_off", "free_item", "better_luck"] = "better_luck"
    discount_percent: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("90.00"))
    reward_note: Optional[str] = Field(default=None, max_length=160)
    color_hex: str = Field(default="#9C2220")
    weight: int = Field(default=10, ge=1, le=1000)

    @field_validator("label")
    @classmethod
    def clean_label(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("reward_note")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return sanitize_text(v) or None

    @field_validator("color_hex")
    @classmethod
    def check_hex(cls, v: str) -> str:
        cleaned = v.strip()
        if not HEX_RE.match(cleaned):
            raise ValueError("Colour must be a 6-digit hex code like #9C2220.")
        return cleaned.upper()


class SpinWheelSliceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    prize_type: str
    discount_percent: Decimal
    reward_note: Optional[str] = None
    color_hex: str
    weight: int
    display_order: int


class PublicSpinWheelSliceOut(BaseModel):
    id: uuid.UUID
    label: str
    prize_type: str
    color_hex: str
    display_order: int


class SpinWheelConfigUpdateIn(BaseModel):
    is_enabled: bool = False
    title: str = Field(default="Spin & Win", min_length=2, max_length=120)
    subtitle: str = Field(default="", max_length=240)
    max_spins_per_customer: int = Field(default=3, ge=1, le=10)
    slices: List[SpinWheelSliceIn] = Field(min_length=4, max_length=15)

    @field_validator("title", "subtitle")
    @classmethod
    def clean_text(cls, v: str) -> str:
        return sanitize_text(v)


class SpinWheelAdminOut(BaseModel):
    is_enabled: bool
    title: str
    subtitle: str
    max_spins_per_customer: int
    slices: List[SpinWheelSliceOut]
    recent_entries: List["SpinWheelEntryAdminOut"] = Field(default_factory=list)


class SpinWheelEntryAdminOut(BaseModel):
    id: uuid.UUID
    customer_email: str
    prize_label: str
    prize_type: str
    discount_percent: Decimal
    reward_note: Optional[str] = None
    is_redeemed: bool
    created_at: datetime


class PublicSpinWheelOut(BaseModel):
    enabled: bool
    title: str = "Spin & Win"
    subtitle: str = ""
    max_spins_per_customer: int = 3
    slices: List[PublicSpinWheelSliceOut] = Field(default_factory=list)


class SpinWheelEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    prize_label: str
    prize_type: str
    discount_percent: Decimal
    reward_note: Optional[str] = None
    is_redeemed: bool
    created_at: datetime


class SpinWheelStatusOut(BaseModel):
    enabled: bool
    spins_used: int
    spins_remaining: int
    max_spins_per_customer: int
    prizes: List[SpinWheelEntryOut] = Field(default_factory=list)


class SpinDrawResultOut(BaseModel):
    winning_index: int
    winning_slice_id: uuid.UUID
    entry: SpinWheelEntryOut
    spins_used: int
    spins_remaining: int

"""Pydantic schemas for admin-controlled festival themes and storefront seasonal effects."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import sanitize_text
from app.schemas.homepage import validate_safe_link_url

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

EffectType = Literal[
    "none",
    "snow",
    "diyas_sparkles",
    "petals",
    "colors_holi",
    "sugarcane_kolam",
    "kites",
    "tricolor",
    "crescents_stars",
    "lanterns",
]
EffectIntensity = Literal["low", "medium", "high"]
CornerArtType = Literal[
    "none",
    "kolam",
    "diya",
    "holly",
    "tricolor_ribbon",
    "marigold",
    "crescent",
    "lotus",
    "sugarcane",
    "bell",
]


def _validate_hex(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not HEX_COLOR_RE.match(cleaned):
        raise ValueError("Colour must be a 6-digit hex code like #183D27.")
    return cleaned.upper()


class FestivalThemeAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    greeting_text: str
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    is_active: bool
    priority: int
    primary_color: str
    accent_color: str
    surface_tint: str
    banner_bg_color: str
    banner_text_color: str
    effect_type: str
    effect_intensity: str
    snow_pile_enabled: bool
    corner_art: str
    banner_image_path: Optional[str] = None
    offer_label: Optional[str] = None
    offer_link: Optional[str] = None
    is_builtin: bool
    is_live_now: bool = False
    created_at: datetime
    updated_at: datetime


class PublicFestivalThemeOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    greeting_text: str
    primary_color: str
    accent_color: str
    surface_tint: str
    banner_bg_color: str
    banner_text_color: str
    effect_type: str
    effect_intensity: str
    snow_pile_enabled: bool
    corner_art: str
    banner_image_path: Optional[str] = None
    offer_label: Optional[str] = None
    offer_link: Optional[str] = None


class FestivalThemeCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: Optional[str] = Field(default=None, max_length=80)
    greeting_text: str = Field(default="", max_length=240)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    is_active: bool = False
    priority: int = Field(default=10, ge=0, le=100)
    primary_color: str = "#183D27"
    accent_color: str = "#C6A65B"
    surface_tint: str = "#F8F5EB"
    banner_bg_color: str = "#183D27"
    banner_text_color: str = "#FFFDF6"
    effect_type: EffectType = "none"
    effect_intensity: EffectIntensity = "medium"
    snow_pile_enabled: bool = False
    corner_art: CornerArtType = "none"
    offer_label: Optional[str] = Field(default=None, max_length=80)
    offer_link: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name", "greeting_text")
    @classmethod
    def clean_text(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("offer_label")
    @classmethod
    def clean_opt_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_text(v)
        return cleaned or None

    @field_validator("offer_link")
    @classmethod
    def check_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)

    @field_validator(
        "primary_color",
        "accent_color",
        "surface_tint",
        "banner_bg_color",
        "banner_text_color",
    )
    @classmethod
    def check_hex(cls, v: str) -> str:
        return _validate_hex(v) or "#183D27"

    @field_validator("slug")
    @classmethod
    def check_slug(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().lower()
        if not SLUG_RE.match(cleaned):
            raise ValueError("Slug may only contain lowercase letters, numbers, and hyphens.")
        return cleaned


class FestivalThemeUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    greeting_text: Optional[str] = Field(default=None, max_length=240)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    is_active: Optional[bool] = None
    priority: Optional[int] = Field(default=None, ge=0, le=100)
    primary_color: Optional[str] = None
    accent_color: Optional[str] = None
    surface_tint: Optional[str] = None
    banner_bg_color: Optional[str] = None
    banner_text_color: Optional[str] = None
    effect_type: Optional[EffectType] = None
    effect_intensity: Optional[EffectIntensity] = None
    snow_pile_enabled: Optional[bool] = None
    corner_art: Optional[CornerArtType] = None
    offer_label: Optional[str] = Field(default=None, max_length=80)
    offer_link: Optional[str] = Field(default=None, max_length=500)
    remove_banner_image: bool = False

    @field_validator("name", "greeting_text")
    @classmethod
    def clean_opt_req_text(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None

    @field_validator("offer_label")
    @classmethod
    def clean_opt_label(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return sanitize_text(v) or None

    @field_validator("offer_link")
    @classmethod
    def check_opt_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)

    @field_validator(
        "primary_color",
        "accent_color",
        "surface_tint",
        "banner_bg_color",
        "banner_text_color",
    )
    @classmethod
    def check_opt_hex(cls, v: Optional[str]) -> Optional[str]:
        return _validate_hex(v)

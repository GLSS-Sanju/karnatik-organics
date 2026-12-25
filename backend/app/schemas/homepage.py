"""Pydantic schemas for homepage banner slider, scrolling ticker, video row, and section switches."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

from app.core.security import sanitize_text


def validate_safe_link_url(value: Optional[str]) -> Optional[str]:
    """Allow only relative single-slash paths ('/shop') or explicit http(s) URLs."""
    if value is None:
        return None
    cleaned = sanitize_text(value)
    if not cleaned:
        return None
    # Reject protocol-relative URLs like //evil.com
    if cleaned.startswith("//"):
        raise ValueError("URL must be a relative path starting with '/' or an http(s) URL.")
    if cleaned.startswith("/"):
        if "\\" in cleaned or any(ord(c) < 32 for c in cleaned):
            raise ValueError("Invalid characters in relative link URL.")
        return cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return cleaned
    raise ValueError("URL must start with '/', 'https://', or 'http://'.")


class HomepageSettingsOut(BaseModel):
    home_banners_enabled: bool = True
    home_banner_autoplay_seconds: int = 5
    home_banner_show_arrows: bool = True
    home_banner_show_dots: bool = True
    home_ticker_enabled: bool = True
    home_ticker_direction: str = "rtl"
    home_ticker_speed_seconds: int = 28
    home_ticker_separator: str = "•"
    home_videos_enabled: bool = True
    home_video_visible_count: int = 5
    home_video_autoplay_seconds: int = 6


class HomepageSettingsUpdateIn(BaseModel):
    home_banners_enabled: Optional[bool] = None
    home_banner_autoplay_seconds: Optional[int] = Field(default=None, ge=2, le=30)
    home_banner_show_arrows: Optional[bool] = None
    home_banner_show_dots: Optional[bool] = None
    home_ticker_enabled: Optional[bool] = None
    home_ticker_direction: Optional[str] = Field(default=None, pattern="^(rtl|ltr)$")
    home_ticker_speed_seconds: Optional[int] = Field(default=None, ge=8, le=120)
    home_ticker_separator: Optional[str] = Field(default=None, min_length=1, max_length=12)
    home_videos_enabled: Optional[bool] = None
    home_video_visible_count: Optional[int] = Field(default=None, ge=1, le=5)
    home_video_autoplay_seconds: Optional[int] = Field(default=None, ge=2, le=30)

    @field_validator("home_ticker_separator")
    @classmethod
    def clean_sep(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_text(v)
        return cleaned or "•"


class HomeBannerOut(BaseModel):
    id: uuid.UUID
    title: str
    heading: Optional[str] = None
    subtext: Optional[str] = None
    button_label: Optional[str] = None
    button_link: Optional[str] = None
    desktop_image_path: str
    mobile_image_path: Optional[str] = None
    alt_text: str
    display_order: int
    is_active: bool
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class PublicHomeBannerOut(BaseModel):
    id: uuid.UUID
    title: str
    heading: Optional[str] = None
    subtext: Optional[str] = None
    button_label: Optional[str] = None
    button_link: Optional[str] = None
    desktop_image_path: str
    mobile_image_path: Optional[str] = None
    alt_text: str
    display_order: int


class PublicBannersPayload(BaseModel):
    enabled: bool
    autoplay_seconds: int
    show_arrows: bool
    show_dots: bool
    items: List[PublicHomeBannerOut]


class TickerItemIn(BaseModel):
    item_type: str = Field(pattern="^(text|product|offer|coupon)$")
    label: str = Field(default="", max_length=200)
    link_url: Optional[str] = Field(default=None, max_length=500)
    product_id: Optional[uuid.UUID] = None
    coupon_id: Optional[uuid.UUID] = None
    is_active: bool = True
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None

    @field_validator("label")
    @classmethod
    def clean_label(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("link_url")
    @classmethod
    def clean_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)


class TickerItemUpdateIn(BaseModel):
    item_type: Optional[str] = Field(default=None, pattern="^(text|product|offer|coupon)$")
    label: Optional[str] = Field(default=None, max_length=200)
    link_url: Optional[str] = Field(default=None, max_length=500)
    product_id: Optional[uuid.UUID] = None
    coupon_id: Optional[uuid.UUID] = None
    is_active: Optional[bool] = None
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None

    @field_validator("label")
    @classmethod
    def clean_opt_label(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None

    @field_validator("link_url")
    @classmethod
    def clean_opt_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)


class TickerItemOut(BaseModel):
    id: uuid.UUID
    item_type: str
    label: str
    link_url: Optional[str] = None
    product_id: Optional[uuid.UUID] = None
    product_name: Optional[str] = None
    product_slug: Optional[str] = None
    coupon_id: Optional[uuid.UUID] = None
    coupon_code: Optional[str] = None
    coupon_active_public: Optional[bool] = None
    display_order: int
    is_active: bool
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class PublicTickerItemOut(BaseModel):
    id: uuid.UUID
    item_type: str
    text: str
    link_url: Optional[str] = None
    coupon_code: Optional[str] = None
    discount_label: Optional[str] = None


class PublicTickerPayload(BaseModel):
    enabled: bool
    direction: str
    speed_seconds: int
    separator: str
    items: List[PublicTickerItemOut]


class HomeVideoOut(BaseModel):
    id: uuid.UUID
    title: str
    product_id: Optional[uuid.UUID] = None
    product_name: Optional[str] = None
    product_slug: Optional[str] = None
    product_price_inr: Optional[Decimal] = None
    webm_path: Optional[str] = None
    mp4_path: Optional[str] = None
    poster_path: Optional[str] = None
    custom_poster: bool
    duration_seconds: Optional[float] = None
    processing_status: str
    processing_error: Optional[str] = None
    display_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PublicHomeVideoOut(BaseModel):
    id: uuid.UUID
    title: str
    product_id: Optional[uuid.UUID] = None
    product_name: Optional[str] = None
    product_slug: Optional[str] = None
    product_price_inr: Optional[Decimal] = None
    webm_path: Optional[str] = None
    mp4_path: Optional[str] = None
    poster_path: Optional[str] = None
    duration_seconds: Optional[float] = None
    display_order: int


class PublicVideosPayload(BaseModel):
    enabled: bool
    visible_count: int
    autoplay_seconds: int
    items: List[PublicHomeVideoOut]


class ReorderIdsIn(BaseModel):
    item_ids: List[uuid.UUID] = Field(min_length=1, max_length=200)


class ToggleActiveIn(BaseModel):
    is_active: bool

"""Strict Pydantic schemas for the Elementor-style Page Builder (9 safe section block types)."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Annotated, Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import sanitize_text
from app.schemas.homepage import validate_safe_link_url

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

RESERVED_SLUGS = {
    "admin",
    "api",
    "shop",
    "products",
    "cart",
    "checkout",
    "order-confirmation",
    "orders",
    "account",
    "login",
    "register",
    "forgot-password",
    "reset-password",
    "about",
    "ingredients",
    "contact",
    "terms",
    "privacy",
    "refund-policy",
    "media",
    "sitemap",
    "robots",
}


def _clean_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = sanitize_text(v)
    return cleaned or None


def _clean_media_url(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    if not cleaned:
        return None
    if cleaned.startswith(("/media/", "/images/")):
        if ".." in cleaned or "\\" in cleaned:
            raise ValueError("Invalid media path.")
        return cleaned
    return validate_safe_link_url(cleaned)


class _BlockBase(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12], max_length=40)


class BannerSlideItem(BaseModel):
    image_url: str = Field(max_length=500)
    alt_text: str = Field(default="", max_length=200)
    heading: Optional[str] = Field(default=None, max_length=160)
    subtext: Optional[str] = Field(default=None, max_length=320)
    button_label: Optional[str] = Field(default=None, max_length=60)
    button_link: Optional[str] = Field(default=None, max_length=500)

    @field_validator("image_url")
    @classmethod
    def check_img(cls, v: str) -> str:
        res = _clean_media_url(v)
        if not res:
            raise ValueError("Slide image URL is required.")
        return res

    @field_validator("alt_text")
    @classmethod
    def clean_alt(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("heading", "subtext", "button_label")
    @classmethod
    def clean_text_opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("button_link")
    @classmethod
    def check_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)


class BannerSliderBlock(_BlockBase):
    type: Literal["banner_slider"] = "banner_slider"
    use_homepage_banners: bool = True
    autoplay_seconds: int = Field(default=5, ge=2, le=30)
    slides: List[BannerSlideItem] = Field(default_factory=list, max_length=9)


class HeadingTextBlock(_BlockBase):
    type: Literal["heading_text"] = "heading_text"
    heading: str = Field(default="", max_length=200)
    subheading: Optional[str] = Field(default=None, max_length=240)
    body: str = Field(default="", max_length=4000)
    align: Literal["left", "center"] = "left"
    button_label: Optional[str] = Field(default=None, max_length=60)
    button_link: Optional[str] = Field(default=None, max_length=500)

    @field_validator("heading", "body")
    @classmethod
    def clean_req(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("subheading", "button_label")
    @classmethod
    def clean_sub(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("button_link")
    @classmethod
    def check_btn_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)


class ImageBlock(_BlockBase):
    type: Literal["image"] = "image"
    image_url: str = Field(default="", max_length=500)
    alt_text: str = Field(default="", max_length=240)
    caption: Optional[str] = Field(default=None, max_length=240)
    link_url: Optional[str] = Field(default=None, max_length=500)
    width_style: Literal["contained", "wide"] = "contained"

    @field_validator("image_url")
    @classmethod
    def check_img(cls, v: str) -> str:
        return _clean_media_url(v) or ""

    @field_validator("alt_text")
    @classmethod
    def clean_alt(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("caption")
    @classmethod
    def clean_cap(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("link_url")
    @classmethod
    def check_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)


class VideoBlock(_BlockBase):
    type: Literal["video"] = "video"
    title: str = Field(default="", max_length=160)
    webm_path: Optional[str] = Field(default=None, max_length=500)
    mp4_path: Optional[str] = Field(default=None, max_length=500)
    poster_path: Optional[str] = Field(default=None, max_length=500)
    autoplay_muted: bool = False

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("webm_path", "mp4_path", "poster_path")
    @classmethod
    def check_media(cls, v: Optional[str]) -> Optional[str]:
        return _clean_media_url(v)


class ProductGridBlock(_BlockBase):
    type: Literal["product_grid"] = "product_grid"
    heading: str = Field(default="Featured Products", max_length=160)
    product_ids: List[uuid.UUID] = Field(default_factory=list, max_length=24)
    category_slug: Optional[str] = Field(default=None, max_length=120)
    only_featured: bool = False
    columns: int = Field(default=4, ge=2, le=5)

    @field_validator("heading")
    @classmethod
    def clean_head(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("category_slug")
    @classmethod
    def clean_cat(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class OfferStripBlock(_BlockBase):
    type: Literal["offer_strip"] = "offer_strip"
    heading: str = Field(default="", max_length=160)
    highlight_text: str = Field(default="", max_length=240)
    coupon_id: Optional[uuid.UUID] = None
    button_label: Optional[str] = Field(default=None, max_length=60)
    button_link: Optional[str] = Field(default=None, max_length=500)

    @field_validator("heading", "highlight_text")
    @classmethod
    def clean_text(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("button_label")
    @classmethod
    def clean_btn(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("button_link")
    @classmethod
    def check_link(cls, v: Optional[str]) -> Optional[str]:
        return validate_safe_link_url(v)


class ScrollingStripBlock(_BlockBase):
    type: Literal["scrolling_strip"] = "scrolling_strip"
    direction: Literal["rtl", "ltr"] = "rtl"
    speed_seconds: int = Field(default=28, ge=8, le=120)
    separator: str = Field(default="•", min_length=1, max_length=8)
    items: List[str] = Field(default_factory=list, max_length=30)

    @field_validator("separator")
    @classmethod
    def clean_sep(cls, v: str) -> str:
        return sanitize_text(v) or "•"

    @field_validator("items")
    @classmethod
    def clean_items(cls, vals: List[str]) -> List[str]:
        return [sanitize_text(x)[:160] for x in vals if sanitize_text(x)]


class FaqItem(BaseModel):
    question: str = Field(min_length=2, max_length=240)
    answer: str = Field(min_length=2, max_length=1500)

    @field_validator("question", "answer")
    @classmethod
    def clean_qa(cls, v: str) -> str:
        return sanitize_text(v)


class FaqBlock(_BlockBase):
    type: Literal["faq"] = "faq"
    heading: str = Field(default="Frequently Asked Questions", max_length=160)
    items: List[FaqItem] = Field(default_factory=list, max_length=25)

    @field_validator("heading")
    @classmethod
    def clean_head(cls, v: str) -> str:
        return sanitize_text(v)


class ContactFormBlock(_BlockBase):
    type: Literal["contact_form"] = "contact_form"
    heading: str = Field(default="Get in Touch", max_length=160)
    intro_text: str = Field(
        default="Have a question about our products or orders? Send us a message.",
        max_length=400,
    )

    @field_validator("heading", "intro_text")
    @classmethod
    def clean_text(cls, v: str) -> str:
        return sanitize_text(v)


PageBlock = Annotated[
    Union[
        BannerSliderBlock,
        HeadingTextBlock,
        ImageBlock,
        VideoBlock,
        ProductGridBlock,
        OfferStripBlock,
        ScrollingStripBlock,
        FaqBlock,
        ContactFormBlock,
    ],
    Field(discriminator="type"),
]


class CustomPageCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    slug: str = Field(min_length=2, max_length=120)
    show_in_menu: bool = False
    menu_label: Optional[str] = Field(default=None, max_length=60)
    menu_order: int = Field(default=0, ge=0, le=999)
    seo_title: Optional[str] = Field(default=None, max_length=160)
    seo_description: Optional[str] = Field(default=None, max_length=320)
    blocks: List[PageBlock] = Field(default_factory=list, max_length=40)

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("menu_label", "seo_title", "seo_description")
    @classmethod
    def clean_meta(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("slug")
    @classmethod
    def check_slug(cls, v: str) -> str:
        cleaned = v.strip().lower().strip("/")
        if not SLUG_RE.match(cleaned):
            raise ValueError("URL slug may only contain lowercase letters, numbers, and hyphens.")
        if cleaned in RESERVED_SLUGS:
            raise ValueError(f"Slug '{cleaned}' is reserved by the storefront.")
        return cleaned


class CustomPageUpdateIn(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=120)
    show_in_menu: Optional[bool] = None
    menu_label: Optional[str] = Field(default=None, max_length=60)
    menu_order: Optional[int] = Field(default=None, ge=0, le=999)
    seo_title: Optional[str] = Field(default=None, max_length=160)
    seo_description: Optional[str] = Field(default=None, max_length=320)
    blocks: Optional[List[PageBlock]] = Field(default=None, max_length=40)

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None

    @field_validator("menu_label", "seo_title", "seo_description")
    @classmethod
    def clean_meta(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("slug")
    @classmethod
    def check_slug(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().lower().strip("/")
        if not SLUG_RE.match(cleaned):
            raise ValueError("URL slug may only contain lowercase letters, numbers, and hyphens.")
        if cleaned in RESERVED_SLUGS:
            raise ValueError(f"Slug '{cleaned}' is reserved by the storefront.")
        return cleaned


class CustomPageAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    slug: str
    status: str
    show_in_menu: bool
    menu_label: Optional[str] = None
    menu_order: int
    seo_title: Optional[str] = None
    seo_description: Optional[str] = None
    blocks: List[Dict[str, Any]] = Field(default_factory=list)
    has_unpublished_changes: bool = False
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class PublicPageMenuItemOut(BaseModel):
    slug: str
    label: str
    menu_order: int


class PublicCustomPageOut(BaseModel):
    slug: str
    title: str
    seo_title: str
    seo_description: str
    blocks: List[Dict[str, Any]]
    published_at: Optional[datetime] = None
    is_preview: bool = False

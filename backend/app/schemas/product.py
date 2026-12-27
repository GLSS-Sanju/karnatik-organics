"""Product catalogue, review, and inventory schemas."""

import re
import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import sanitize_text

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    slug: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    is_active: bool


class ProductImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    file_path: str
    alt_text: str
    display_order: int
    is_primary: bool


class ProductVideoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    title: str
    label: str
    webm_path: Optional[str] = None
    mp4_path: Optional[str] = None
    poster_path: Optional[str] = None
    custom_poster: bool = False
    duration_seconds: Optional[float] = None
    processing_status: str = "uploading"
    processing_error: Optional[str] = None
    display_order: int = 0
    created_at: datetime
    updated_at: datetime


class VideoReorderIn(BaseModel):
    video_ids: List[uuid.UUID] = Field(min_length=1, max_length=20)


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: Optional[str] = Field(default=None, max_length=120)
    comment: str = Field(min_length=5, max_length=1500)

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, v: str) -> str:
        cleaned = sanitize_text(v)
        if len(cleaned) < 5:
            raise ValueError("Review comment must be at least 5 characters.")
        return cleaned


class ReviewOut(BaseModel):
    id: uuid.UUID
    reviewer_name: str
    rating: int
    title: Optional[str] = None
    comment: str
    verified_purchase: bool = False
    created_at: datetime


class ProductSummaryOut(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    slug: str
    short_description: str
    price_inr: Decimal
    discount_percent: Decimal = Decimal("0.00")
    effective_price_inr: Decimal
    cost_price_inr: Optional[Decimal] = None
    gst_percent: Optional[Decimal] = None
    hsn_code: Optional[str] = None
    weight_grams: int
    category_id: uuid.UUID
    category_name: str
    is_featured: bool
    is_bestseller: bool
    is_active: bool
    is_placeholder_data: bool
    available_quantity: int
    stock_status: str
    primary_image: Optional[str] = None
    ingredients: str
    created_at: datetime
    updated_at: datetime


class ProductDetailOut(ProductSummaryOut):
    description: str
    benefits: str
    usage_instructions: str
    storage_instructions: str
    images: List[ProductImageOut]
    videos: List[ProductVideoOut] = []
    average_rating: Optional[float] = None
    review_count: int = 0
    reviews: List[ReviewOut] = []


class ProductCreateIn(BaseModel):
    category_id: uuid.UUID
    sku: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=150)
    slug: Optional[str] = Field(default=None, max_length=180)
    short_description: str = Field(min_length=5, max_length=320)
    description: str = Field(min_length=10, max_length=5000)
    price_inr: Decimal = Field(ge=Decimal("0.00"), le=Decimal("999999.99"))
    discount_percent: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("90.00"))
    cost_price_inr: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("999999.99"))
    gst_percent: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("28.00"))
    hsn_code: Optional[str] = Field(default=None, max_length=20)
    weight_grams: int = Field(gt=0, le=50000)
    ingredients: str = Field(min_length=2, max_length=3000)
    benefits: str = Field(min_length=2, max_length=3000)
    usage_instructions: str = Field(min_length=2, max_length=2000)
    storage_instructions: str = Field(min_length=2, max_length=2000)
    initial_stock: int = Field(default=0, ge=0, le=100000)
    low_stock_threshold: int = Field(default=5, ge=0, le=10000)
    is_featured: bool = False
    is_bestseller: bool = False
    is_active: bool = True
    is_placeholder_data: bool = False

    @field_validator(
        "sku",
        "name",
        "short_description",
        "description",
        "ingredients",
        "benefits",
        "usage_instructions",
        "storage_instructions",
    )
    @classmethod
    def clean_strings(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().lower()
        if not SLUG_RE.match(cleaned):
            raise ValueError("Slug may only contain lowercase letters, numbers, and hyphens.")
        return cleaned


class ProductUpdateIn(BaseModel):
    category_id: Optional[uuid.UUID] = None
    sku: Optional[str] = Field(default=None, min_length=2, max_length=60)
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    slug: Optional[str] = Field(default=None, max_length=180)
    short_description: Optional[str] = Field(default=None, min_length=5, max_length=320)
    description: Optional[str] = Field(default=None, min_length=10, max_length=5000)
    price_inr: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("999999.99"))
    discount_percent: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("90.00"))
    cost_price_inr: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("999999.99"))
    gst_percent: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("28.00"))
    hsn_code: Optional[str] = Field(default=None, max_length=20)
    weight_grams: Optional[int] = Field(default=None, gt=0, le=50000)
    ingredients: Optional[str] = Field(default=None, min_length=2, max_length=3000)
    benefits: Optional[str] = Field(default=None, min_length=2, max_length=3000)
    usage_instructions: Optional[str] = Field(default=None, min_length=2, max_length=2000)
    storage_instructions: Optional[str] = Field(default=None, min_length=2, max_length=2000)
    is_featured: Optional[bool] = None
    is_bestseller: Optional[bool] = None
    is_active: Optional[bool] = None
    is_placeholder_data: Optional[bool] = None

    @field_validator(
        "sku",
        "name",
        "short_description",
        "description",
        "ingredients",
        "benefits",
        "usage_instructions",
        "storage_instructions",
    )
    @classmethod
    def clean_opt_strings(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None


class ImageReorderIn(BaseModel):
    image_ids: List[uuid.UUID] = Field(min_length=1)
    primary_image_id: uuid.UUID


class InventoryAdjustIn(BaseModel):
    quantity_delta: int = Field(ge=-10000, le=10000)
    reason: str = Field(pattern="^(restock|manual_adjustment|damage_writeoff)$")
    note: Optional[str] = Field(default=None, max_length=255)
    low_stock_threshold: Optional[int] = Field(default=None, ge=0, le=10000)

    @field_validator("quantity_delta")
    @classmethod
    def check_nonzero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("Quantity change must be non-zero.")
        return v

    @field_validator("note")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v else None


class InventoryItemOut(BaseModel):
    product_id: uuid.UUID
    sku: str
    product_name: str
    available_quantity: int
    low_stock_threshold: int
    stock_status: str
    is_active: bool
    updated_at: datetime


class InventoryTransactionOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    quantity_delta: int
    quantity_after: int
    reason: str
    reference_order_id: Optional[uuid.UUID] = None
    note: Optional[str] = None
    created_at: datetime


class WishlistItemOut(BaseModel):
    product: ProductSummaryOut
    added_at: datetime

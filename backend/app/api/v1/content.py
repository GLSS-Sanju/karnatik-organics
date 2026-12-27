"""Public and Admin CRUD endpoints for Ingredients, Existing Product Ingredients, & Our Story."""

from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.cache import public_cache
from app.core.database import get_db, utcnow
from app.core.security import sanitize_text
from app.models.ingredient import IngredientEntry, StorySection
from app.models.product import Product
from app.services.order_service import get_store_settings

router = APIRouter(tags=["content"])

DEFAULT_STORY_HEADING = "Made slowly. Chosen thoughtfully."
DEFAULT_STORY_BODY = (
    "Every formula is created with a clear purpose—from gentle cleansing and oil balance to softness "
    "and everyday nourishment. We do not use premade soap bases. Instead, we work from the oils and "
    "ingredients themselves so each bar reflects the care behind it.\n\n"
    "Our first collection features distinctive soaps including Coconut Radiance, Lemon Fresh, "
    "Lavender Meadow, Marine Green, and French Rose. Each one brings together a different blend of "
    "botanical ingredients for a simple, grounded cleansing ritual.\n\n"
    "This is only the beginning. As Karnatik Organics grows, we will continue creating purposeful "
    "products made with transparency, care and respect for the skin."
)
DEFAULT_STORY_MISSION = (
    "To craft thoughtful, small-batch handmade soaps and present clear ingredient, weight, and care "
    "details so customers know exactly what they bring into their daily routine."
)
DEFAULT_STORY_VISION = (
    "To grow an enduring Karnataka skincare brand rooted in local craftsmanship, fair pricing, and "
    "transparent self-reliant operations without exaggerated claims."
)


class IngredientIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    subtitle: Optional[str] = Field(default=None, max_length=160)
    description: str = Field(min_length=2, max_length=4000)
    benefits: Optional[str] = Field(default=None, max_length=2000)
    product_id: Optional[uuid.UUID] = None
    display_order: int = Field(default=0, ge=0, le=9999)
    is_active: bool = True

    @field_validator("title", "description")
    @classmethod
    def clean_required(cls, v: str) -> str:
        cleaned = sanitize_text(v).strip()
        if len(cleaned) < 2:
            raise ValueError("Field must be at least 2 characters.")
        return cleaned

    @field_validator("subtitle", "benefits")
    @classmethod
    def clean_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_text(v).strip()
        return cleaned or None


class IngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    subtitle: Optional[str] = None
    description: str
    benefits: Optional[str] = None
    product_id: Optional[uuid.UUID] = None
    display_order: int
    is_active: bool


class ProductIngredientUpdateIn(BaseModel):
    ingredients: str = Field(min_length=2, max_length=4000)
    benefits: Optional[str] = Field(default=None, max_length=4000)
    weight_grams: Optional[int] = Field(default=None, ge=10, le=5000)
    is_placeholder_data: bool = False

    @field_validator("ingredients")
    @classmethod
    def clean_ing(cls, v: str) -> str:
        cleaned = sanitize_text(v).strip()
        if len(cleaned) < 2:
            raise ValueError("Ingredients must be at least 2 characters.")
        return cleaned

    @field_validator("benefits")
    @classmethod
    def clean_ben(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return sanitize_text(v).strip() or None


class ProductIngredientOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    weight_grams: int
    ingredients: str
    benefits: str
    is_placeholder_data: bool


class OurStoryIn(BaseModel):
    our_story_heading: Optional[str] = Field(default="", max_length=200)
    our_story_body: Optional[str] = Field(default="", max_length=5000)
    our_story_mission: Optional[str] = Field(default="", max_length=2000)
    our_story_vision: Optional[str] = Field(default="", max_length=2000)

    @field_validator("our_story_heading", "our_story_body", "our_story_mission", "our_story_vision")
    @classmethod
    def clean_story(cls, v: Optional[str]) -> str:
        return sanitize_text(v or "").strip()


class StorySectionIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    tag: Optional[str] = Field(default=None, max_length=80)
    body: str = Field(min_length=2, max_length=5000)
    display_order: int = Field(default=0, ge=0, le=9999)
    is_active: bool = True

    @field_validator("title", "body")
    @classmethod
    def clean_req(cls, v: str) -> str:
        cleaned = sanitize_text(v).strip()
        if len(cleaned) < 2:
            raise ValueError("Field must be at least 2 characters.")
        return cleaned

    @field_validator("tag")
    @classmethod
    def clean_tag(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return sanitize_text(v).strip() or None


class StorySectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    tag: Optional[str] = None
    body: str
    display_order: int
    is_active: bool


# --- Ingredient Highlights (New / Custom) ---

@router.get("/public/ingredients", response_model=List[IngredientOut])
def list_public_ingredients(db: Session = Depends(get_db)) -> List[IngredientOut]:
    rows = db.execute(
        select(IngredientEntry)
        .where(IngredientEntry.is_active.is_(True))
        .order_by(IngredientEntry.display_order.asc(), IngredientEntry.created_at.asc())
    ).scalars().all()
    return [IngredientOut.model_validate(r) for r in rows]


@router.get("/admin/ingredients", response_model=List[IngredientOut])
def admin_list_ingredients(
    _principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> List[IngredientOut]:
    rows = db.execute(
        select(IngredientEntry)
        .order_by(IngredientEntry.display_order.asc(), IngredientEntry.created_at.asc())
    ).scalars().all()
    return [IngredientOut.model_validate(r) for r in rows]


@router.post(
    "/admin/ingredients",
    response_model=IngredientOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_create_ingredient(
    payload: IngredientIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> IngredientOut:
    entry = IngredientEntry(**payload.model_dump())
    db.add(entry)
    db.flush()
    write_audit_log(
        db,
        action="ingredient.create",
        resource_type="ingredient_entry",
        resource_id=str(entry.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": entry.title},
        request=request,
    )
    db.commit()
    db.refresh(entry)
    return IngredientOut.model_validate(entry)


@router.patch(
    "/admin/ingredients/{entry_id}",
    response_model=IngredientOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_ingredient(
    entry_id: uuid.UUID,
    payload: IngredientIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> IngredientOut:
    entry = db.execute(select(IngredientEntry).where(IngredientEntry.id == entry_id)).scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingredient entry not found.")
    for k, v in payload.model_dump().items():
        setattr(entry, k, v)
    entry.updated_at = utcnow()
    write_audit_log(
        db,
        action="ingredient.update",
        resource_type="ingredient_entry",
        resource_id=str(entry.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": entry.title},
        request=request,
    )
    db.commit()
    db.refresh(entry)
    return IngredientOut.model_validate(entry)


@router.delete(
    "/admin/ingredients/{entry_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_ingredient(
    entry_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> dict:
    entry = db.execute(select(IngredientEntry).where(IngredientEntry.id == entry_id)).scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingredient entry not found.")
    title = entry.title
    db.delete(entry)
    write_audit_log(
        db,
        action="ingredient.delete",
        resource_type="ingredient_entry",
        resource_id=str(entry_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": title},
        request=request,
    )
    db.commit()
    return {"deleted": True, "id": str(entry_id)}


# --- Existing Product Ingredients (Edit Old) ---

@router.get("/admin/content/product-ingredients", response_model=List[ProductIngredientOut])
def admin_list_product_ingredients(
    _principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> List[ProductIngredientOut]:
    rows = db.execute(select(Product).order_by(Product.name.asc())).scalars().all()
    return [
        ProductIngredientOut(
            id=p.id,
            name=p.name,
            slug=p.slug,
            weight_grams=p.weight_grams,
            ingredients=p.ingredients or "",
            benefits=p.benefits or "",
            is_placeholder_data=bool(p.is_placeholder_data),
        )
        for p in rows
    ]


@router.patch(
    "/admin/content/product-ingredients/{product_id}",
    response_model=ProductIngredientOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_product_ingredients(
    product_id: uuid.UUID,
    payload: ProductIngredientUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> ProductIngredientOut:
    product = db.execute(select(Product).where(Product.id == product_id)).scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    product.ingredients = payload.ingredients
    if payload.benefits is not None:
        product.benefits = payload.benefits
    if payload.weight_grams is not None:
        product.weight_grams = payload.weight_grams
    product.is_placeholder_data = payload.is_placeholder_data
    product.updated_at = utcnow()
    write_audit_log(
        db,
        action="content.product_ingredients_update",
        resource_type="product",
        resource_id=str(product.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"name": product.name},
        request=request,
    )
    db.commit()
    db.refresh(product)
    public_cache.delete(f"public:product:{product.slug}")
    public_cache.delete_prefix("public:products:")
    return ProductIngredientOut(
        id=product.id,
        name=product.name,
        slug=product.slug,
        weight_grams=product.weight_grams,
        ingredients=product.ingredients or "",
        benefits=product.benefits or "",
        is_placeholder_data=bool(product.is_placeholder_data),
    )


# --- Main Our Story (Pre-filled with Existing Default Copy) ---

@router.get("/admin/our-story")
def admin_get_our_story(
    _principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> dict:
    row = get_store_settings(db)
    return {
        "our_story_heading": (row.our_story_heading or "").strip() or DEFAULT_STORY_HEADING,
        "our_story_body": (row.our_story_body or "").strip() or DEFAULT_STORY_BODY,
        "our_story_mission": (row.our_story_mission or "").strip() or DEFAULT_STORY_MISSION,
        "our_story_vision": (row.our_story_vision or "").strip() or DEFAULT_STORY_VISION,
    }


@router.patch("/admin/our-story", dependencies=[Depends(require_csrf)])
def admin_update_our_story(
    payload: OurStoryIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> dict:
    row = get_store_settings(db)
    row.our_story_heading = payload.our_story_heading
    row.our_story_body = payload.our_story_body
    row.our_story_mission = payload.our_story_mission
    row.our_story_vision = payload.our_story_vision
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="our_story.update",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        request=request,
    )
    db.commit()
    public_cache.delete("public:store_info")
    return admin_get_our_story(principal, db)


# --- Additional Story Sections CRUD (Add New / Edit / Delete) ---

@router.get("/public/story-sections", response_model=List[StorySectionOut])
def list_public_story_sections(db: Session = Depends(get_db)) -> List[StorySectionOut]:
    rows = db.execute(
        select(StorySection)
        .where(StorySection.is_active.is_(True))
        .order_by(StorySection.display_order.asc(), StorySection.created_at.asc())
    ).scalars().all()
    return [StorySectionOut.model_validate(r) for r in rows]


@router.get("/admin/story-sections", response_model=List[StorySectionOut])
def admin_list_story_sections(
    _principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> List[StorySectionOut]:
    rows = db.execute(
        select(StorySection)
        .order_by(StorySection.display_order.asc(), StorySection.created_at.asc())
    ).scalars().all()
    return [StorySectionOut.model_validate(r) for r in rows]


@router.post(
    "/admin/story-sections",
    response_model=StorySectionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_create_story_section(
    payload: StorySectionIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> StorySectionOut:
    row = StorySection(**payload.model_dump())
    db.add(row)
    db.flush()
    write_audit_log(
        db,
        action="story_section.create",
        resource_type="story_section",
        resource_id=str(row.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": row.title},
        request=request,
    )
    db.commit()
    db.refresh(row)
    return StorySectionOut.model_validate(row)


@router.patch(
    "/admin/story-sections/{section_id}",
    response_model=StorySectionOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_story_section(
    section_id: uuid.UUID,
    payload: StorySectionIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> StorySectionOut:
    row = db.execute(select(StorySection).where(StorySection.id == section_id)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story section not found.")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="story_section.update",
        resource_type="story_section",
        resource_id=str(row.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": row.title},
        request=request,
    )
    db.commit()
    db.refresh(row)
    return StorySectionOut.model_validate(row)


@router.delete(
    "/admin/story-sections/{section_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_story_section(
    section_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("content.manage")),
    db: Session = Depends(get_db),
) -> dict:
    row = db.execute(select(StorySection).where(StorySection.id == section_id)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story section not found.")
    title = row.title
    db.delete(row)
    write_audit_log(
        db,
        action="story_section.delete",
        resource_type="story_section",
        resource_id=str(section_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": title},
        request=request,
    )
    db.commit()
    return {"deleted": True, "id": str(section_id)}

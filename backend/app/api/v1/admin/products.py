"""Admin product, category, and validated image upload management endpoints."""

import re
import uuid
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.api.v1.products import _to_product_summary
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.security import sanitize_text
from app.core.storage import delete_stored_product_image, save_validated_product_image
from app.models.order import OrderItem
from app.models.product import (
    Category,
    Inventory,
    InventoryTransaction,
    Product,
    ProductImage,
    Review,
)
from app.models.user import CustomerProfile, User
from app.schemas.admin import AdminReviewOut, ReviewModerationIn
from app.schemas.product import (
    CategoryIn,
    CategoryOut,
    ImageReorderIn,
    ProductCreateIn,
    ProductDetailOut,
    ProductImageOut,
    ProductSummaryOut,
    ProductUpdateIn,
)

router = APIRouter(prefix="/admin", tags=["admin-products"])


def _slugify(text_val: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text_val.strip().lower()).strip("-")
    return slug or f"item-{uuid.uuid4().hex[:6]}"


@router.get("/categories", response_model=List[CategoryOut])
def admin_list_categories(
    _principal: AdminPrincipal = Depends(require_permission("products.read")),
    db: Session = Depends(get_db),
) -> List[CategoryOut]:
    rows = db.execute(select(Category).order_by(Category.name.asc())).scalars().all()
    return [CategoryOut.model_validate(c) for c in rows]


@router.post(
    "/categories",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_create_category(
    payload: CategoryIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> CategoryOut:
    slug = payload.slug or _slugify(payload.name)
    exists = db.execute(
        select(Category).where((Category.slug == slug) | (Category.name == payload.name))
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A category with this name or slug already exists.",
        )
    cat = Category(
        name=payload.name,
        slug=slug,
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(cat)
    db.flush()
    write_audit_log(
        db,
        action="category.create",
        resource_type="category",
        resource_id=str(cat.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"name": cat.name},
        request=request,
    )
    db.commit()
    db.refresh(cat)
    return CategoryOut.model_validate(cat)


@router.get("/products", response_model=List[ProductSummaryOut])
def admin_list_products(
    _principal: AdminPrincipal = Depends(require_permission("products.read")),
    db: Session = Depends(get_db),
) -> List[ProductSummaryOut]:
    """List all active and inactive products for management."""
    stmt = (
        select(Product)
        .options(
            joinedload(Product.category),
            joinedload(Product.images),
            joinedload(Product.inventory),
        )
        .order_by(Product.created_at.desc())
    )
    rows = db.execute(stmt).unique().scalars().all()
    return [_to_product_summary(p) for p in rows]


@router.get("/products/{product_id}", response_model=ProductDetailOut)
def admin_get_product(
    product_id: uuid.UUID,
    _principal: AdminPrincipal = Depends(require_permission("products.read")),
    db: Session = Depends(get_db),
) -> ProductDetailOut:
    product = (
        db.execute(
            select(Product)
            .options(
                joinedload(Product.category),
                joinedload(Product.images),
                joinedload(Product.inventory),
            )
            .where(Product.id == product_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    summary = _to_product_summary(product)
    return ProductDetailOut(
        **summary.model_dump(),
        description=product.description,
        benefits=product.benefits,
        usage_instructions=product.usage_instructions,
        storage_instructions=product.storage_instructions,
        images=[ProductImageOut.model_validate(img) for img in product.images],
        average_rating=None,
        review_count=0,
        reviews=[],
    )


@router.post(
    "/products",
    response_model=ProductDetailOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_create_product(
    payload: ProductCreateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> ProductDetailOut:
    """Create a new product and initialize its inventory record."""
    category = db.execute(
        select(Category).where(Category.id == payload.category_id)
    ).scalar_one_or_none()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    slug = payload.slug or _slugify(payload.name)
    duplicate = db.execute(
        select(Product).where((Product.sku == payload.sku) | (Product.slug == slug))
    ).scalar_one_or_none()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with this SKU or slug already exists.",
        )

    product = Product(
        category_id=payload.category_id,
        sku=payload.sku,
        name=payload.name,
        slug=slug,
        short_description=payload.short_description,
        description=payload.description,
        price_inr=payload.price_inr.quantize(Decimal("0.01")),
        weight_grams=payload.weight_grams,
        ingredients=payload.ingredients,
        benefits=payload.benefits,
        usage_instructions=payload.usage_instructions,
        storage_instructions=payload.storage_instructions,
        is_featured=payload.is_featured,
        is_bestseller=payload.is_bestseller,
        is_active=payload.is_active,
        is_placeholder_data=payload.is_placeholder_data,
    )
    db.add(product)
    db.flush()

    db.add(
        Inventory(
            product_id=product.id,
            available_quantity=payload.initial_stock,
            low_stock_threshold=payload.low_stock_threshold,
        )
    )
    if payload.initial_stock > 0:
        db.add(
            InventoryTransaction(
                product_id=product.id,
                quantity_delta=payload.initial_stock,
                quantity_after=payload.initial_stock,
                reason="restock",
                performed_by_user_id=principal.user.id,
                note="Initial stock on product creation",
            )
        )

    write_audit_log(
        db,
        action="product.create",
        resource_type="product",
        resource_id=str(product.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"sku": product.sku, "name": product.name},
        request=request,
    )
    db.commit()

    return admin_get_product(product.id, principal, db)


@router.patch(
    "/products/{product_id}",
    response_model=ProductDetailOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_product(
    product_id: uuid.UUID,
    payload: ProductUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> ProductDetailOut:
    """Update product fields, verified ingredients/benefits, INR price, and visibility."""
    product = db.execute(select(Product).where(Product.id == product_id)).scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "category_id" in update_data:
        cat = db.execute(
            select(Category).where(Category.id == update_data["category_id"])
        ).scalar_one_or_none()
        if not cat:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    if "sku" in update_data or "slug" in update_data:
        new_sku = update_data.get("sku", product.sku)
        new_slug = update_data.get("slug", product.slug)
        conflict = db.execute(
            select(Product).where(
                Product.id != product.id,
                (Product.sku == new_sku) | (Product.slug == new_slug),
            )
        ).scalar_one_or_none()
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another product already uses this SKU or slug.",
            )

    for key, val in update_data.items():
        if key == "price_inr" and val is not None:
            setattr(product, key, Decimal(val).quantize(Decimal("0.01")))
        else:
            setattr(product, key, val)

    product.updated_at = utcnow()
    write_audit_log(
        db,
        action="product.update",
        resource_type="product",
        resource_id=str(product.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"updated_fields": sorted(update_data.keys())},
        request=request,
    )
    db.commit()

    return admin_get_product(product.id, principal, db)


@router.delete("/products/{product_id}", dependencies=[Depends(require_csrf)])
def admin_delete_product(
    product_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> dict:
    """Delete a product if unreferenced by orders; otherwise prevent deletion to protect order history."""
    product = (
        db.execute(
            select(Product).options(joinedload(Product.images)).where(Product.id == product_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    has_orders = db.execute(
        select(OrderItem.id).where(OrderItem.product_id == product.id)
    ).first()
    if has_orders:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a product linked to existing orders. Mark it as inactive instead.",
        )

    settings = get_settings()
    for img in product.images:
        delete_stored_product_image(img.file_path, settings.resolved_upload_dir)

    prod_name = product.name
    prod_sku = product.sku
    db.delete(product)
    write_audit_log(
        db,
        action="product.delete",
        resource_type="product",
        resource_id=str(product_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"sku": prod_sku, "name": prod_name},
        request=request,
    )
    db.commit()
    return {"message": "Product deleted permanently."}


@router.post(
    "/products/{product_id}/images",
    response_model=ProductImageOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def admin_upload_product_image(
    product_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    alt_text: str = Form(default=""),
    is_primary: bool = Form(default=False),
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> ProductImageOut:
    """Validate, strip EXIF, re-encode, and store a product image outside executable paths."""
    product = (
        db.execute(
            select(Product).options(joinedload(Product.images)).where(Product.id == product_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    settings = get_settings()
    stored_path = await save_validated_product_image(
        file,
        upload_dir=settings.resolved_upload_dir,
        max_bytes=settings.max_upload_bytes,
    )

    clean_alt = sanitize_text(alt_text) or f"{product.name} handmade soap"
    make_primary = is_primary or len(product.images) == 0
    if make_primary:
        for existing in product.images:
            existing.is_primary = False

    next_order = (max((i.display_order for i in product.images), default=-1) + 1)
    img = ProductImage(
        product_id=product.id,
        file_path=stored_path,
        alt_text=clean_alt[:255],
        display_order=next_order,
        is_primary=make_primary,
    )
    db.add(img)
    write_audit_log(
        db,
        action="product.image_upload",
        resource_type="product_image",
        resource_id=str(product.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"file_path": stored_path},
        request=request,
    )
    db.commit()
    db.refresh(img)
    return ProductImageOut.model_validate(img)


@router.patch(
    "/products/{product_id}/images/reorder",
    response_model=List[ProductImageOut],
    dependencies=[Depends(require_csrf)],
)
def admin_reorder_product_images(
    product_id: uuid.UUID,
    payload: ImageReorderIn,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> List[ProductImageOut]:
    images = db.execute(
        select(ProductImage).where(ProductImage.product_id == product_id)
    ).scalars().all()
    if not images:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No images found.")

    by_id = {img.id: img for img in images}
    if payload.primary_image_id not in by_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Primary image ID invalid."
        )
    for idx, img_id in enumerate(payload.image_ids):
        if img_id in by_id:
            by_id[img_id].display_order = idx
    for img in images:
        img.is_primary = img.id == payload.primary_image_id
    db.commit()

    refreshed = db.execute(
        select(ProductImage)
        .where(ProductImage.product_id == product_id)
        .order_by(ProductImage.display_order.asc())
    ).scalars().all()
    return [ProductImageOut.model_validate(i) for i in refreshed]


@router.delete(
    "/products/{product_id}/images/{image_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_product_image(
    product_id: uuid.UUID,
    image_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> dict:
    img = db.execute(
        select(ProductImage).where(
            ProductImage.id == image_id, ProductImage.product_id == product_id
        )
    ).scalar_one_or_none()
    if not img:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")

    was_primary = img.is_primary
    file_path = img.file_path
    db.delete(img)
    db.flush()

    if was_primary:
        replacement = db.execute(
            select(ProductImage)
            .where(ProductImage.product_id == product_id)
            .order_by(ProductImage.display_order.asc())
        ).scalars().first()
        if replacement:
            replacement.is_primary = True

    settings = get_settings()
    delete_stored_product_image(file_path, settings.resolved_upload_dir)
    write_audit_log(
        db,
        action="product.image_delete",
        resource_type="product_image",
        resource_id=str(image_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"file_path": file_path},
        request=request,
    )
    db.commit()
    return {"message": "Product image deleted."}


@router.get("/reviews", response_model=List[AdminReviewOut])
def admin_list_reviews(
    _principal: AdminPrincipal = Depends(require_permission("products.read")),
    db: Session = Depends(get_db),
) -> List[AdminReviewOut]:
    """List customer product reviews for moderation."""
    rows = db.execute(
        select(Review, Product.name, CustomerProfile.full_name)
        .join(Product, Product.id == Review.product_id)
        .join(User, User.id == Review.user_id)
        .outerjoin(CustomerProfile, CustomerProfile.user_id == User.id)
        .order_by(Review.created_at.desc())
    ).all()
    return [
        AdminReviewOut(
            id=rev.id,
            product_id=rev.product_id,
            product_name=product_name,
            reviewer_name=full_name or "Customer",
            rating=rev.rating,
            title=rev.title,
            comment=rev.comment,
            is_approved=rev.is_approved,
            created_at=rev.created_at,
        )
        for rev, product_name, full_name in rows
    ]


@router.patch(
    "/reviews/{review_id}",
    response_model=AdminReviewOut,
    dependencies=[Depends(require_csrf)],
)
def admin_moderate_review(
    review_id: uuid.UUID,
    payload: ReviewModerationIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> AdminReviewOut:
    """Approve or hide a customer product review with audit logging."""
    row = db.execute(
        select(Review, Product.name, CustomerProfile.full_name)
        .join(Product, Product.id == Review.product_id)
        .join(User, User.id == Review.user_id)
        .outerjoin(CustomerProfile, CustomerProfile.user_id == User.id)
        .where(Review.id == review_id)
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")

    rev, product_name, full_name = row
    rev.is_approved = payload.is_approved
    rev.updated_at = utcnow()
    write_audit_log(
        db,
        action="review.moderate",
        resource_type="review",
        resource_id=str(rev.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"is_approved": payload.is_approved, "product_name": product_name},
        request=request,
    )
    db.commit()
    db.refresh(rev)
    return AdminReviewOut(
        id=rev.id,
        product_id=rev.product_id,
        product_name=product_name,
        reviewer_name=full_name or "Customer",
        rating=rev.rating,
        title=rev.title,
        comment=rev.comment,
        is_approved=rev.is_approved,
        created_at=rev.created_at,
    )

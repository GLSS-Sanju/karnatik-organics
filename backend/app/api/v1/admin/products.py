"""Admin product, category, and validated image upload management endpoints."""

import re
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.api.v1.products import _to_product_summary
from app.core.cache import public_cache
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
    ProductVideo,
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
    ProductVideoOut,
    VideoReorderIn,
)
from app.services.media_service import (
    delete_home_media_url,
    delete_home_video_files,
    enqueue_video_conversion,
    save_staged_video_upload,
    save_validated_home_image,
)

MAX_PRODUCT_IMAGES = 20
MAX_PRODUCT_VIDEOS = 20
ALLOWED_VIDEO_LABELS = {"features", "packaging", "how_its_made"}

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
    public_cache.delete("public:categories")
    return CategoryOut.model_validate(cat)


@router.get("/products", response_model=List[ProductSummaryOut])
def admin_list_products(
    principal: AdminPrincipal = Depends(require_permission("products.read")),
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
    can_see_cost = "investments.manage" in principal.permissions
    return [_to_product_summary(p, include_cost=can_see_cost) for p in rows]


@router.get("/products/{product_id}", response_model=ProductDetailOut)
def admin_get_product(
    product_id: uuid.UUID,
    principal: AdminPrincipal = Depends(require_permission("products.read")),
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
    summary = _to_product_summary(
        product, include_cost=("investments.manage" in principal.permissions)
    )
    videos = (
        db.execute(
            select(ProductVideo)
            .where(ProductVideo.product_id == product.id)
            .order_by(ProductVideo.display_order.asc(), ProductVideo.created_at.asc())
        )
        .scalars()
        .all()
    )
    return ProductDetailOut(
        **summary.model_dump(),
        description=product.description,
        benefits=product.benefits,
        usage_instructions=product.usage_instructions,
        storage_instructions=product.storage_instructions,
        images=[ProductImageOut.model_validate(img) for img in product.images],
        videos=[ProductVideoOut.model_validate(v) for v in videos],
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
        discount_percent=payload.discount_percent.quantize(Decimal("0.01")),
        cost_price_inr=(
            payload.cost_price_inr.quantize(Decimal("0.01"))
            if "investments.manage" in principal.permissions
            else Decimal("0.00")
        ),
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
    public_cache.delete("public:ticker", "public:home_videos")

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
        if key == "cost_price_inr" and "investments.manage" not in principal.permissions:
            continue
        if key in ("price_inr", "discount_percent", "cost_price_inr") and val is not None:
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
    public_cache.delete("public:ticker", "public:home_videos")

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
    for vid in db.execute(select(ProductVideo).where(ProductVideo.product_id == product.id)).scalars().all():
        delete_home_video_files(
            home_upload_dir=settings.resolved_home_upload_dir,
            source_path=vid.source_path,
            webm_path=vid.webm_path,
            mp4_path=vid.mp4_path,
            poster_path=vid.poster_path,
        )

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
    public_cache.delete("public:ticker", "public:home_videos")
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
    if len(product.images) >= MAX_PRODUCT_IMAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum of {MAX_PRODUCT_IMAGES} photos allowed per product.",
        )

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


@router.put(
    "/products/{product_id}/images/{image_id}/replace",
    response_model=ProductImageOut,
    dependencies=[Depends(require_csrf)],
)
async def admin_replace_product_image(
    product_id: uuid.UUID,
    image_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    alt_text: str = Form(default=""),
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> ProductImageOut:
    """Replace an existing product photo while preserving its order and primary status."""
    img = db.execute(
        select(ProductImage).where(
            ProductImage.id == image_id, ProductImage.product_id == product_id
        )
    ).scalar_one_or_none()
    if not img:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")

    settings = get_settings()
    new_path = await save_validated_product_image(
        file,
        upload_dir=settings.resolved_upload_dir,
        max_bytes=settings.max_upload_bytes,
    )
    old_path = img.file_path
    img.file_path = new_path
    if alt_text.strip():
        img.alt_text = sanitize_text(alt_text)[:255]
    write_audit_log(
        db,
        action="product.image_replace",
        resource_type="product_image",
        resource_id=str(image_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"old_path": old_path, "new_path": new_path},
        request=request,
    )
    db.commit()
    delete_stored_product_image(old_path, settings.resolved_upload_dir)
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


# ---------------------------------------------------------------------------
# Product Gallery Videos (up to 20 labeled videos per product)
# ---------------------------------------------------------------------------

def _validate_video_label(label: str) -> str:
    cleaned = (label or "").strip().lower()
    if cleaned not in ALLOWED_VIDEO_LABELS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid video label. Allowed: features, packaging, how_its_made.",
        )
    return cleaned


@router.get("/products/{product_id}/videos", response_model=List[ProductVideoOut])
def admin_list_product_videos(
    product_id: uuid.UUID,
    _principal: AdminPrincipal = Depends(require_permission("products.read")),
    db: Session = Depends(get_db),
) -> List[ProductVideoOut]:
    rows = (
        db.execute(
            select(ProductVideo)
            .where(ProductVideo.product_id == product_id)
            .order_by(ProductVideo.display_order.asc(), ProductVideo.created_at.asc())
        )
        .scalars()
        .all()
    )
    return [ProductVideoOut.model_validate(v) for v in rows]


@router.post(
    "/products/{product_id}/videos",
    response_model=ProductVideoOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def admin_upload_product_video(
    product_id: uuid.UUID,
    request: Request,
    title: str = Form(...),
    label: str = Form(default="features"),
    video: UploadFile = File(...),
    poster: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> ProductVideoOut:
    """Upload a product gallery video (max 20 per product) and queue FFmpeg conversion."""
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    count = (
        db.execute(select(func.count(ProductVideo.id)).where(ProductVideo.product_id == product_id)).scalar()
        or 0
    )
    if count >= MAX_PRODUCT_VIDEOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum of {MAX_PRODUCT_VIDEOS} videos allowed per product.",
        )

    clean_title = sanitize_text(title)[:160]
    if not clean_title:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Video title is required.")
    clean_label = _validate_video_label(label)

    settings = get_settings()
    staged_source = await save_staged_video_upload(
        video,
        home_upload_dir=settings.resolved_home_upload_dir,
        max_bytes=settings.max_video_upload_bytes,
    )

    poster_url: Optional[str] = None
    has_custom_poster = False
    if poster and poster.filename:
        try:
            poster_url, _ = await save_validated_home_image(
                poster,
                home_upload_dir=settings.resolved_home_upload_dir,
                subdir="posters",
                max_bytes=settings.max_banner_upload_bytes,
                max_width=1280,
                max_height=720,
                generate_mobile_variant=False,
            )
            has_custom_poster = True
        except Exception:
            staged_source.unlink(missing_ok=True)
            raise

    max_order = (
        db.execute(
            select(func.coalesce(func.max(ProductVideo.display_order), -1)).where(
                ProductVideo.product_id == product_id
            )
        ).scalar()
    )
    item = ProductVideo(
        product_id=product_id,
        title=clean_title,
        label=clean_label,
        source_path=str(staged_source),
        poster_path=poster_url,
        custom_poster=has_custom_poster,
        processing_status="uploading",
        display_order=int(max_order) + 1,
    )
    db.add(item)
    db.flush()
    write_audit_log(
        db,
        action="product.video_upload",
        resource_type="product_video",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"product_id": str(product_id), "label": clean_label, "title": clean_title},
        request=request,
    )
    db.commit()
    enqueue_video_conversion(item.id, kind="product")
    db.refresh(item)
    return ProductVideoOut.model_validate(item)


@router.patch(
    "/products/{product_id}/videos/reorder",
    response_model=List[ProductVideoOut],
    dependencies=[Depends(require_csrf)],
)
def admin_reorder_product_videos(
    product_id: uuid.UUID,
    payload: VideoReorderIn,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> List[ProductVideoOut]:
    rows = (
        db.execute(select(ProductVideo).where(ProductVideo.product_id == product_id))
        .scalars()
        .all()
    )
    by_id = {v.id: v for v in rows}
    for idx, vid_id in enumerate(payload.video_ids):
        if vid_id in by_id:
            by_id[vid_id].display_order = idx
    db.commit()
    return admin_list_product_videos(product_id, principal, db)


@router.patch(
    "/products/{product_id}/videos/{video_id}",
    response_model=ProductVideoOut,
    dependencies=[Depends(require_csrf)],
)
async def admin_update_product_video(
    product_id: uuid.UUID,
    video_id: uuid.UUID,
    request: Request,
    title: Optional[str] = Form(default=None),
    label: Optional[str] = Form(default=None),
    video: Optional[UploadFile] = File(default=None),
    poster: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> ProductVideoOut:
    item = db.execute(
        select(ProductVideo).where(
            ProductVideo.id == video_id, ProductVideo.product_id == product_id
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")

    if title is not None and title.strip():
        item.title = sanitize_text(title)[:160]
    if label is not None:
        item.label = _validate_video_label(label)

    settings = get_settings()
    if poster and poster.filename:
        old_poster = item.poster_path
        new_poster, _ = await save_validated_home_image(
            poster,
            home_upload_dir=settings.resolved_home_upload_dir,
            subdir="posters",
            max_bytes=settings.max_banner_upload_bytes,
            max_width=1280,
            max_height=720,
            generate_mobile_variant=False,
        )
        item.poster_path = new_poster
        item.custom_poster = True
        delete_home_media_url(old_poster, settings.resolved_home_upload_dir)

    should_reconvert = False
    if video and video.filename:
        new_staged = await save_staged_video_upload(
            video,
            home_upload_dir=settings.resolved_home_upload_dir,
            max_bytes=settings.max_video_upload_bytes,
        )
        if item.source_path:
            delete_home_video_files(
                home_upload_dir=settings.resolved_home_upload_dir,
                source_path=item.source_path,
            )
        item.source_path = str(new_staged)
        item.processing_status = "uploading"
        item.processing_error = None
        should_reconvert = True

    item.updated_at = utcnow()
    write_audit_log(
        db,
        action="product.video_update",
        resource_type="product_video",
        resource_id=str(video_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"replaced_video": should_reconvert, "label": item.label},
        request=request,
    )
    db.commit()
    if should_reconvert:
        enqueue_video_conversion(item.id, kind="product")
    db.refresh(item)
    return ProductVideoOut.model_validate(item)


@router.post(
    "/products/{product_id}/videos/{video_id}/retry",
    response_model=ProductVideoOut,
    dependencies=[Depends(require_csrf)],
)
def admin_retry_product_video(
    product_id: uuid.UUID,
    video_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> ProductVideoOut:
    item = db.execute(
        select(ProductVideo).where(
            ProductVideo.id == video_id, ProductVideo.product_id == product_id
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")
    if not item.source_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Original source file is no longer available. Please re-upload the video.",
        )
    item.processing_status = "uploading"
    item.processing_error = None
    item.updated_at = utcnow()
    write_audit_log(
        db,
        action="product.video_retry",
        resource_type="product_video",
        resource_id=str(video_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        request=request,
    )
    db.commit()
    enqueue_video_conversion(item.id, kind="product")
    db.refresh(item)
    return ProductVideoOut.model_validate(item)


@router.delete(
    "/products/{product_id}/videos/{video_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_product_video(
    product_id: uuid.UUID,
    video_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("products.write")),
    db: Session = Depends(get_db),
) -> dict:
    item = db.execute(
        select(ProductVideo).where(
            ProductVideo.id == video_id, ProductVideo.product_id == product_id
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")
    settings = get_settings()
    delete_home_video_files(
        home_upload_dir=settings.resolved_home_upload_dir,
        source_path=item.source_path,
        webm_path=item.webm_path,
        mp4_path=item.mp4_path,
        poster_path=item.poster_path,
    )
    db.delete(item)
    write_audit_log(
        db,
        action="product.video_delete",
        resource_type="product_video",
        resource_id=str(video_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"product_id": str(product_id)},
        request=request,
    )
    db.commit()
    return {"message": "Product video deleted."}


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

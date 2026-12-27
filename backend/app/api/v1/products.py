"""Public product catalogue, filtering, product details, and customer reviews."""

from decimal import Decimal
import math
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_customer, require_csrf
from app.core.cache import public_cache
from app.core.database import get_db, utcnow
from app.core.rate_limit import get_client_ip, rate_limiter
from app.models.order import Order, OrderItem
from app.models.product import Category, Inventory, Product, ProductVideo, Review
from app.models.user import CustomerProfile, User
from app.schemas.product import (
    CategoryOut,
    ProductDetailOut,
    ProductImageOut,
    ProductSummaryOut,
    ProductVideoOut,
    ReviewIn,
    ReviewOut,
)

router = APIRouter(tags=["products"])


def _to_product_summary(product: Product, *, include_cost: bool = False) -> ProductSummaryOut:
    inv = product.inventory
    avail = inv.available_quantity if inv else 0
    stock_status = inv.stock_status if inv else "out_of_stock"
    primary_img = None
    if product.images:
        primaries = [img for img in product.images if img.is_primary]
        primary_img = (primaries[0] if primaries else product.images[0]).file_path

    return ProductSummaryOut(
        id=product.id,
        sku=product.sku,
        name=product.name,
        slug=product.slug,
        short_description=product.short_description,
        price_inr=Decimal(product.price_inr),
        discount_percent=Decimal(product.discount_percent or 0),
        effective_price_inr=product.effective_price_inr,
        cost_price_inr=Decimal(product.cost_price_inr or 0) if include_cost else None,
        gst_percent=(
            Decimal(product.gst_percent) if getattr(product, "gst_percent", None) is not None else None
        ),
        hsn_code=getattr(product, "hsn_code", None),
        weight_grams=product.weight_grams,
        category_id=product.category_id,
        category_name=product.category.name if product.category else "Uncategorized",
        is_featured=product.is_featured,
        is_bestseller=product.is_bestseller,
        is_active=product.is_active,
        is_placeholder_data=product.is_placeholder_data,
        available_quantity=avail,
        stock_status=stock_status,
        primary_image=primary_img,
        ingredients=product.ingredients,
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(response: Response, db: Session = Depends(get_db)) -> List[CategoryOut]:
    """List active product categories (cached)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json("public:categories")
    if cached is not None:
        return [CategoryOut.model_validate(c) for c in cached]
    rows = db.execute(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.name.asc())
    ).scalars().all()
    out = [CategoryOut.model_validate(c) for c in rows]
    public_cache.set_json("public:categories", [c.model_dump(mode="json") for c in out])
    return out


@router.get("/products", response_model=List[ProductSummaryOut])
def list_products(
    request: Request,
    response: Response,
    search: Optional[str] = Query(default=None, max_length=120),
    category: Optional[str] = Query(default=None, max_length=120),
    sort: str = Query(default="featured", pattern="^(featured|price_asc|price_desc|newest)$"),
    featured: Optional[bool] = Query(default=None),
    bestseller: Optional[bool] = Query(default=None),
    discounted: Optional[bool] = Query(default=None),
    min_price: Optional[Decimal] = Query(default=None, ge=0),
    max_price: Optional[Decimal] = Query(default=None, ge=0),
    in_stock: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[ProductSummaryOut]:
    """Browse active products with search, category, price range, availability, sorting, and pagination."""
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Minimum price cannot exceed maximum price.",
        )

    if search and search.strip():
        rate_limiter.check("products_search", get_client_ip(request), max_requests=60, window_seconds=60)

    is_cacheable = not (search and search.strip())
    cache_key = (
        f"public:products:cat={category or ''}:sort={sort}:feat={featured}:"
        f"best={bestseller}:disc={discounted}:min={min_price}:max={max_price}:"
        f"stock={in_stock}:p={page}:ps={page_size}"
    )
    if is_cacheable:
        response.headers["Cache-Control"] = "public, max-age=30"
        cached = public_cache.get_json(cache_key)
        if cached is not None:
            response.headers["X-Total-Count"] = str(cached["total_count"])
            response.headers["X-Page"] = str(page)
            response.headers["X-Page-Size"] = str(page_size)
            response.headers["X-Total-Pages"] = str(cached["total_pages"])
            return [ProductSummaryOut.model_validate(p) for p in cached["items"]]

    filters = [Product.is_active.is_(True)]
    need_cat_join = False
    need_inv_join = False

    if search and search.strip():
        # Escape SQL LIKE wildcards so user input cannot trigger expensive pattern scans
        escaped = (
            search.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        term = f"%{escaped}%"
        filters.append(
            or_(
                Product.name.ilike(term, escape="\\"),
                Product.short_description.ilike(term, escape="\\"),
                Product.ingredients.ilike(term, escape="\\"),
            )
        )

    if category and category.strip():
        need_cat_join = True
        filters.append(Category.slug == category.strip().lower())

    if featured is not None:
        filters.append(Product.is_featured.is_(featured))
    if bestseller is not None:
        filters.append(Product.is_bestseller.is_(bestseller))
    if discounted is True:
        filters.append(Product.discount_percent > 0)
    if min_price is not None:
        filters.append(Product.price_inr >= min_price)
    if max_price is not None:
        filters.append(Product.price_inr <= max_price)
    if in_stock is True:
        need_inv_join = True
        filters.append(Inventory.available_quantity > 0)

    count_stmt = select(func.count(func.distinct(Product.id))).select_from(Product)
    stmt = select(Product).options(
        joinedload(Product.category),
        joinedload(Product.images),
        joinedload(Product.inventory),
    )
    if need_cat_join:
        count_stmt = count_stmt.join(Category)
        stmt = stmt.join(Category)
    if need_inv_join:
        count_stmt = count_stmt.join(Inventory)
        stmt = stmt.join(Inventory)

    count_stmt = count_stmt.where(*filters)
    stmt = stmt.where(*filters)

    if sort == "price_asc":
        stmt = stmt.order_by(Product.price_inr.asc(), Product.id.asc())
    elif sort == "price_desc":
        stmt = stmt.order_by(Product.price_inr.desc(), Product.id.asc())
    elif sort == "newest":
        stmt = stmt.order_by(Product.created_at.desc(), Product.id.asc())
    else:
        stmt = stmt.order_by(Product.is_featured.desc(), Product.created_at.asc(), Product.id.asc())

    total_count = int(db.execute(count_stmt).scalar() or 0)
    total_pages = max(1, math.ceil(total_count / page_size)) if total_count > 0 else 1
    offset = (page - 1) * page_size
    page_items = db.execute(stmt.offset(offset).limit(page_size)).unique().scalars().all()

    response.headers["X-Total-Count"] = str(total_count)
    response.headers["X-Page"] = str(page)
    response.headers["X-Page-Size"] = str(page_size)
    response.headers["X-Total-Pages"] = str(total_pages)

    items = [_to_product_summary(p) for p in page_items]
    if is_cacheable:
        public_cache.set_json(
            cache_key,
            {
                "total_count": total_count,
                "total_pages": total_pages,
                "items": [i.model_dump(mode="json") for i in items],
            },
            ttl_seconds=30,
        )
    return items


@router.get("/products/{slug}", response_model=ProductDetailOut)
def get_product_detail(slug: str, db: Session = Depends(get_db)) -> ProductDetailOut:
    """Fetch complete details, image gallery, stock, and approved reviews for one soap."""
    stmt = (
        select(Product)
        .options(
            joinedload(Product.category),
            joinedload(Product.images),
            joinedload(Product.inventory),
        )
        .where(Product.slug == slug.strip().lower(), Product.is_active.is_(True))
    )
    product = db.execute(stmt).unique().scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    review_rows = db.execute(
        select(Review, CustomerProfile.full_name)
        .join(User, User.id == Review.user_id)
        .outerjoin(CustomerProfile, CustomerProfile.user_id == User.id)
        .where(Review.product_id == product.id, Review.is_approved.is_(True))
        .order_by(Review.created_at.desc())
    ).all()

    reviewer_ids = [rev.user_id for rev, _ in review_rows]
    verified_buyer_ids = set()
    if reviewer_ids:
        verified_buyer_ids = set(
            db.execute(
                select(Order.user_id)
                .join(OrderItem, OrderItem.order_id == Order.id)
                .where(
                    OrderItem.product_id == product.id,
                    Order.status == "delivered",
                    Order.user_id.in_(reviewer_ids),
                )
            )
            .scalars()
            .all()
        )

    reviews_out = [
        ReviewOut(
            id=rev.id,
            reviewer_name=full_name or "Verified Customer",
            rating=rev.rating,
            title=rev.title,
            comment=rev.comment,
            verified_purchase=rev.user_id in verified_buyer_ids,
            created_at=rev.created_at,
        )
        for rev, full_name in review_rows
    ]
    avg_rating = (
        round(sum(r.rating for r in reviews_out) / len(reviews_out), 2) if reviews_out else None
    )

    summary = _to_product_summary(product)
    ready_videos = (
        db.execute(
            select(ProductVideo)
            .where(
                ProductVideo.product_id == product.id,
                ProductVideo.processing_status == "ready",
            )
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
        videos=[
            ProductVideoOut.model_validate(v)
            for v in ready_videos
            if (v.webm_path or v.mp4_path)
        ],
        average_rating=avg_rating,
        review_count=len(reviews_out),
        reviews=reviews_out,
    )


@router.post(
    "/products/{slug}/reviews",
    response_model=ReviewOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def submit_product_review(
    slug: str,
    payload: ReviewIn,
    request: Request,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> ReviewOut:
    """Create or update the authenticated customer's review for a product."""
    rate_limiter.check("product_review", f"{get_client_ip(request)}:{customer.id}", max_requests=10, window_seconds=300)
    product = db.execute(
        select(Product).where(Product.slug == slug.strip().lower(), Product.is_active.is_(True))
    ).scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == customer.id)
    ).scalar_one_or_none()

    existing = db.execute(
        select(Review).where(Review.product_id == product.id, Review.user_id == customer.id)
    ).scalar_one_or_none()
    if existing:
        existing.rating = payload.rating
        existing.title = payload.title
        existing.comment = payload.comment
        existing.updated_at = utcnow()
        review = existing
    else:
        review = Review(
            product_id=product.id,
            user_id=customer.id,
            rating=payload.rating,
            title=payload.title,
            comment=payload.comment,
            is_approved=True,
        )
        db.add(review)

    db.commit()
    db.refresh(review)

    verified_buyer = (
        db.execute(
            select(Order.id)
            .join(OrderItem, OrderItem.order_id == Order.id)
            .where(
                Order.user_id == customer.id,
                OrderItem.product_id == product.id,
                Order.status == "delivered",
            )
        ).first()
        is not None
    )

    return ReviewOut(
        id=review.id,
        reviewer_name=profile.full_name if profile else "Customer",
        rating=review.rating,
        title=review.title,
        comment=review.comment,
        verified_purchase=verified_buyer,
        created_at=review.created_at,
    )

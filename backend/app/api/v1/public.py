"""Public store metadata, contact form, newsletter, health, and SEO endpoints."""

import os
from decimal import Decimal
from typing import List
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_csrf
from app.core.cache import public_cache
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.email import send_email_if_configured
from app.core.rate_limit import get_client_ip, rate_limiter
from app.core.security import hash_lookup_key
from app.models.festival import FestivalTheme
from app.models.homepage import HomeBanner, HomeVideo, TickerItem
from app.models.page import CustomPage
from app.schemas.festival import PublicFestivalThemeOut
from app.schemas.page import PublicCustomPageOut, PublicPageMenuItemOut
from app.models.operations import ContactMessage, NewsletterSubscriber
from app.models.order import Coupon
from app.models.product import Category, Product
from app.schemas.admin import (
    ContactMessageIn,
    NewsletterSubscribeIn,
    PromotedOfferOut,
    PublicStoreInfoOut,
)
from app.schemas.homepage import (
    PublicBannersPayload,
    PublicHomeBannerOut,
    PublicHomeVideoOut,
    PublicTickerItemOut,
    PublicTickerPayload,
    PublicVideosPayload,
)
from app.services.notification_service import ensure_utc
from app.services.order_service import get_store_settings
from app.services.report_service import serialize_store_info

router = APIRouter(tags=["public"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> Response:
    """Basic liveness and database connectivity check."""
    try:
        db.execute(text("SELECT 1"))
        return JSONResponse(status_code=200, content={"status": "ok", "database": "connected"})
    except OperationalError:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unreachable"},
        )


@router.get("/health/live")
def health_live() -> dict:
    """Lightweight process liveness probe (no DB or disk IO)."""
    return {"status": "ok"}


@router.get("/health/ready")
def health_ready(db: Session = Depends(get_db)) -> Response:
    """Readiness probe verifying DB connectivity, writable storage, and free disk space."""
    import shutil

    checks = {"database": "ok", "storage": "ok", "disk": "ok"}
    healthy = True

    try:
        db.execute(text("SELECT 1"))
    except OperationalError:
        checks["database"] = "unavailable"
        healthy = False

    settings = get_settings()
    try:
        storage_root = settings.resolved_upload_dir
        storage_root.mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(storage_root)
        free_mb = usage.free // (1024 * 1024)
        if free_mb < settings.min_free_disk_mb:
            checks["disk"] = "low"
            healthy = False
    except OSError:
        checks["storage"] = "unavailable"
        healthy = False

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "ready" if healthy else "degraded", "checks": checks},
    )


@router.get("/public/store-info", response_model=PublicStoreInfoOut)
def get_public_store_info(response: Response, db: Session = Depends(get_db)) -> PublicStoreInfoOut:
    """Return non-sensitive store configuration needed by the storefront (cached)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json("public:store_info")
    if cached is not None:
        return PublicStoreInfoOut.model_validate(cached)
    row = get_store_settings(db)
    app_settings = get_settings()
    result = serialize_store_info(
        row,
        payment_gateway_enabled=app_settings.payment_gateway_enabled,
        include_admin_secrets=False,
    )
    public_cache.set_json("public:store_info", result.model_dump(mode="json"))
    return result


@router.get("/public/offers", response_model=List[PromotedOfferOut])
def get_public_offers(db: Session = Depends(get_db)) -> List[PromotedOfferOut]:
    """Return active promoted festival/coupon deals without leaking private usage history."""
    now = utcnow()
    rows = db.execute(
        select(Coupon)
        .where(Coupon.is_active.is_(True), Coupon.is_promoted.is_(True))
        .order_by(Coupon.created_at.desc())
    ).scalars().all()
    offers: List[PromotedOfferOut] = []
    for c in rows:
        if ensure_utc(c.valid_from) > now:
            continue
        if c.valid_until and ensure_utc(c.valid_until) < now:
            continue
        slots_remaining = None
        if c.max_redemptions is not None:
            slots_remaining = max(0, c.max_redemptions - c.redemptions_count)
            if slots_remaining <= 0:
                continue
        offers.append(
            PromotedOfferOut(
                id=c.id,
                description=c.description,
                discount_mode=c.discount_mode,
                discount_percent=Decimal(c.discount_percent),
                lucky_min_percent=Decimal(c.lucky_min_percent),
                lucky_max_percent=Decimal(c.lucky_max_percent),
                min_order_inr=Decimal(c.min_order_inr),
                slots_remaining=slots_remaining,
                single_use_per_user=c.single_use_per_user,
                valid_until=c.valid_until,
            )
        )
    return offers


def _is_in_schedule(starts_at, ends_at, now) -> bool:
    if starts_at and ensure_utc(starts_at) > now:
        return False
    if ends_at and ensure_utc(ends_at) < now:
        return False
    return True


def _is_coupon_publicly_eligible(coupon: Coupon, now) -> bool:
    if not coupon or not coupon.is_active:
        return False
    if coupon.valid_from and ensure_utc(coupon.valid_from) > now:
        return False
    if coupon.valid_until and ensure_utc(coupon.valid_until) < now:
        return False
    if coupon.max_redemptions is not None and coupon.redemptions_count >= coupon.max_redemptions:
        return False
    return True


@router.get("/public/pages/menu", response_model=List[PublicPageMenuItemOut])
def get_public_pages_menu(response: Response, db: Session = Depends(get_db)) -> List[PublicPageMenuItemOut]:
    """Return published custom pages flagged to show in storefront navigation (cached)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json("public:pages:menu")
    if cached is not None:
        return [PublicPageMenuItemOut.model_validate(x) for x in cached]
    rows = (
        db.execute(
            select(CustomPage)
            .where(CustomPage.status == "published", CustomPage.show_in_menu.is_(True))
            .order_by(CustomPage.menu_order.asc(), CustomPage.title.asc())
        )
        .scalars()
        .all()
    )
    items = [
        PublicPageMenuItemOut(
            slug=p.slug,
            label=p.menu_label or p.title,
            menu_order=p.menu_order,
        )
        for p in rows
    ]
    public_cache.set_json("public:pages:menu", [i.model_dump(mode="json") for i in items])
    return items


@router.get("/public/pages/{slug}", response_model=PublicCustomPageOut)
def get_public_custom_page(slug: str, response: Response, db: Session = Depends(get_db)) -> PublicCustomPageOut:
    """Return published custom page snapshot; drafts are strictly hidden (404)."""
    import json

    cleaned = slug.strip().lower()
    cache_key = f"public:pages:{cleaned}"
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json(cache_key)
    if cached is not None:
        return PublicCustomPageOut.model_validate(cached)

    page = db.execute(
        select(CustomPage).where(CustomPage.slug == cleaned, CustomPage.status == "published")
    ).scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    try:
        blocks = json.loads(page.published_blocks_json or "[]")
    except json.JSONDecodeError:
        blocks = []

    # Hide expired/inactive/exhausted coupon offer details in offer_strip blocks
    now = utcnow()
    safe_blocks = []
    for blk in blocks:
        if isinstance(blk, dict) and blk.get("type") == "offer_strip" and blk.get("coupon_id"):
            try:
                import uuid as _uuid

                coupon = db.get(Coupon, _uuid.UUID(str(blk["coupon_id"])))
            except (ValueError, TypeError):
                coupon = None
            if not coupon or not _is_coupon_publicly_eligible(coupon, now):
                continue
            blk = {**blk}
            if coupon.discount_mode == "lucky_range":
                blk["discount_label"] = f"{Decimal(coupon.lucky_min_percent):g}%–{Decimal(coupon.lucky_max_percent):g}% OFF"
            else:
                blk["discount_label"] = f"{Decimal(coupon.discount_percent):g}% OFF"
        safe_blocks.append(blk)

    result = PublicCustomPageOut(
        slug=page.slug,
        title=page.title,
        seo_title=page.seo_title or f"{page.title} | Karnatik Organics",
        seo_description=page.seo_description or "",
        blocks=safe_blocks,
        published_at=page.published_at,
        is_preview=False,
    )
    public_cache.set_json(cache_key, result.model_dump(mode="json"))
    return result


@router.get("/public/active-festival")
def get_public_active_festival(response: Response, db: Session = Depends(get_db)):
    """Return the highest-priority active, in-schedule festival theme or null (cached)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json("public:active_festival")
    if cached is not None:
        return cached.get("festival")
    now = utcnow()
    rows = (
        db.execute(
            select(FestivalTheme)
            .where(FestivalTheme.is_active.is_(True))
            .order_by(FestivalTheme.priority.desc(), FestivalTheme.updated_at.desc())
        )
        .scalars()
        .all()
    )
    active = next(
        (f for f in rows if _is_in_schedule(f.starts_at, f.ends_at, now)),
        None,
    )
    if not active:
        public_cache.set_json("public:active_festival", {"festival": None})
        return None
    data = PublicFestivalThemeOut(
        id=active.id,
        slug=active.slug,
        name=active.name,
        greeting_text=active.greeting_text,
        primary_color=active.primary_color,
        accent_color=active.accent_color,
        surface_tint=active.surface_tint,
        banner_bg_color=active.banner_bg_color,
        banner_text_color=active.banner_text_color,
        effect_type=active.effect_type,
        effect_intensity=active.effect_intensity,
        snow_pile_enabled=active.snow_pile_enabled,
        corner_art=active.corner_art,
        banner_image_path=active.banner_image_path,
        offer_label=active.offer_label,
        offer_link=active.offer_link,
    ).model_dump(mode="json")
    public_cache.set_json("public:active_festival", {"festival": data})
    return data


@router.get("/public/home-banners", response_model=PublicBannersPayload)
def get_public_home_banners(response: Response, db: Session = Depends(get_db)) -> PublicBannersPayload:
    """Return active, in-schedule homepage banner slides and slider settings (cached)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json("public:home_banners")
    if cached is not None:
        return PublicBannersPayload.model_validate(cached)
    store = get_store_settings(db)
    if not store.home_banners_enabled:
        payload = PublicBannersPayload(
            enabled=False,
            autoplay_seconds=store.home_banner_autoplay_seconds,
            show_arrows=store.home_banner_show_arrows,
            show_dots=store.home_banner_show_dots,
            items=[],
        )
        public_cache.set_json("public:home_banners", payload.model_dump(mode="json"))
        return payload
    now = utcnow()
    rows = db.execute(
        select(HomeBanner)
        .where(HomeBanner.is_active.is_(True))
        .order_by(HomeBanner.display_order.asc(), HomeBanner.created_at.asc())
    ).scalars().all()
    items = [
        PublicHomeBannerOut(
            id=b.id,
            title=b.title,
            heading=b.heading,
            subtext=b.subtext,
            button_label=b.button_label,
            button_link=b.button_link,
            desktop_image_path=b.desktop_image_path,
            mobile_image_path=b.mobile_image_path,
            alt_text=b.alt_text or b.heading or b.title or "Karnatik Organics banner",
            display_order=b.display_order,
        )
        for b in rows
        if _is_in_schedule(b.starts_at, b.ends_at, now)
    ][:9]
    payload = PublicBannersPayload(
        enabled=True,
        autoplay_seconds=store.home_banner_autoplay_seconds,
        show_arrows=store.home_banner_show_arrows,
        show_dots=store.home_banner_show_dots,
        items=items,
    )
    public_cache.set_json("public:home_banners", payload.model_dump(mode="json"))
    return payload


@router.get("/public/ticker", response_model=PublicTickerPayload)
def get_public_ticker(response: Response, db: Session = Depends(get_db)) -> PublicTickerPayload:
    """Return active, in-schedule scrolling ticker items; auto-hides invalid/expired coupons (cached)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json("public:ticker")
    if cached is not None:
        return PublicTickerPayload.model_validate(cached)
    store = get_store_settings(db)
    if not store.home_ticker_enabled:
        payload = PublicTickerPayload(
            enabled=False,
            direction=store.home_ticker_direction,
            speed_seconds=store.home_ticker_speed_seconds,
            separator=store.home_ticker_separator,
            items=[],
        )
        public_cache.set_json("public:ticker", payload.model_dump(mode="json"))
        return payload
    now = utcnow()
    rows = (
        db.execute(
            select(TickerItem)
            .options(joinedload(TickerItem.product), joinedload(TickerItem.coupon))
            .where(TickerItem.is_active.is_(True))
            .order_by(TickerItem.display_order.asc(), TickerItem.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )
    items: List[PublicTickerItemOut] = []
    for row in rows:
        if not _is_in_schedule(row.starts_at, row.ends_at, now):
            continue
        if row.item_type == "product":
            if not row.product or not row.product.is_active:
                continue
            items.append(
                PublicTickerItemOut(
                    id=row.id,
                    item_type="product",
                    text=row.label or row.product.name,
                    link_url=f"/products/{row.product.slug}",
                )
            )
        elif row.item_type == "coupon":
            coupon = row.coupon
            if not coupon or not _is_coupon_publicly_eligible(coupon, now):
                continue
            if coupon.discount_mode == "lucky_range":
                lo = Decimal(coupon.lucky_min_percent).normalize()
                hi = Decimal(coupon.lucky_max_percent).normalize()
                disc_label = f"{lo:f}%–{hi:f}% OFF"
            else:
                pct = Decimal(coupon.discount_percent).normalize()
                disc_label = f"{pct:f}% OFF"
            items.append(
                PublicTickerItemOut(
                    id=row.id,
                    item_type="coupon",
                    text=row.label or f"Special Offer: {disc_label}",
                    link_url="/shop",
                    coupon_code=None,
                    discount_label=disc_label,
                )
            )
        else:
            if not row.label:
                continue
            items.append(
                PublicTickerItemOut(
                    id=row.id,
                    item_type=row.item_type,
                    text=row.label,
                    link_url=row.link_url,
                )
            )
    payload = PublicTickerPayload(
        enabled=True,
        direction=store.home_ticker_direction,
        speed_seconds=store.home_ticker_speed_seconds,
        separator=store.home_ticker_separator,
        items=items,
    )
    public_cache.set_json("public:ticker", payload.model_dump(mode="json"))
    return payload


@router.get("/public/home-videos", response_model=PublicVideosPayload)
def get_public_home_videos(response: Response, db: Session = Depends(get_db)) -> PublicVideosPayload:
    """Return active, fully converted ('ready') homepage videos for the auto-playing video row (cached)."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json("public:home_videos")
    if cached is not None:
        return PublicVideosPayload.model_validate(cached)
    store = get_store_settings(db)
    if not store.home_videos_enabled:
        payload = PublicVideosPayload(
            enabled=False,
            visible_count=store.home_video_visible_count,
            autoplay_seconds=store.home_video_autoplay_seconds,
            items=[],
        )
        public_cache.set_json("public:home_videos", payload.model_dump(mode="json"))
        return payload
    rows = (
        db.execute(
            select(HomeVideo)
            .options(joinedload(HomeVideo.product))
            .where(HomeVideo.is_active.is_(True), HomeVideo.processing_status == "ready")
            .order_by(HomeVideo.display_order.asc(), HomeVideo.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )
    items: List[PublicHomeVideoOut] = []
    for v in rows:
        if not v.webm_path and not v.mp4_path:
            continue
        prod = v.product if (v.product and v.product.is_active) else None
        items.append(
            PublicHomeVideoOut(
                id=v.id,
                title=v.title,
                product_id=prod.id if prod else None,
                product_name=prod.name if prod else None,
                product_slug=prod.slug if prod else None,
                product_price_inr=Decimal(prod.price_inr) if prod else None,
                webm_path=v.webm_path,
                mp4_path=v.mp4_path,
                poster_path=v.poster_path,
                duration_seconds=v.duration_seconds,
                display_order=v.display_order,
            )
        )
    payload = PublicVideosPayload(
        enabled=True,
        visible_count=store.home_video_visible_count,
        autoplay_seconds=store.home_video_autoplay_seconds,
        items=items,
    )
    public_cache.set_json("public:home_videos", payload.model_dump(mode="json"))
    return payload


@router.post("/public/contact",status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def submit_contact_form(
    payload: ContactMessageIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Validate and persist a customer inquiry locally (plus optional SMTP notification)."""
    ip = get_client_ip(request)
    rate_limiter.check("public_contact", ip, max_requests=5, window_seconds=300)

    msg = ContactMessage(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        subject=payload.subject,
        message=payload.message,
    )
    db.add(msg)
    db.commit()

    store = get_store_settings(db)
    if store.business_email:
        send_email_if_configured(
            to_email=store.business_email,
            subject=f"[Karnatik Organics Contact] {payload.subject}",
            body_text=(
                f"From: {payload.name} <{payload.email}>\n"
                f"Phone: {payload.phone or 'N/A'}\n\n"
                f"{payload.message}"
            ),
        )

    return {"message": "Thank you for contacting Karnatik Organics. Your message has been received."}


@router.post("/public/newsletter", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def subscribe_newsletter(
    payload: NewsletterSubscribeIn,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Subscribe an email address if newsletter is enabled in store settings."""
    ip = get_client_ip(request)
    rate_limiter.check("public_newsletter", ip, max_requests=5, window_seconds=300)

    store = get_store_settings(db)
    if not store.newsletter_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Newsletter subscriptions are currently disabled.",
        )

    email_digest = hash_lookup_key(payload.email, purpose="newsletter")
    existing = db.execute(
        select(NewsletterSubscriber).where(NewsletterSubscriber.email_hash == email_digest)
    ).scalar_one_or_none()
    if not existing:
        db.add(NewsletterSubscriber(email=payload.email, email_hash=email_digest))
        db.commit()

    return {"message": "Subscribed successfully."}


def _resolve_public_base_url() -> str:
    """Resolve public storefront origin safely without leaking localhost on Vercel."""
    configured = get_settings().public_base_url.strip().rstrip("/")
    is_localhost = "localhost" in configured.lower() or "127.0.0.1" in configured
    if os.getenv("VERCEL") == "1" and (not configured or is_localhost):
        for env_key in ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL", "VERCEL_URL"):
            env_host = os.getenv(env_key, "").strip().rstrip("/")
            if env_host:
                return env_host if env_host.startswith(("http://", "https://")) else f"https://{env_host}"
    return configured


@router.get("/seo/sitemap.xml")
def get_sitemap_xml(db: Session = Depends(get_db)) -> Response:
    """Generate dynamic XML sitemap for static pages, categories, and active products with images."""
    base_url = _resolve_public_base_url()
    static_routes = [
        ("/", "weekly", "1.0"),
        ("/shop", "daily", "0.9"),
        ("/ingredients", "monthly", "0.8"),
        ("/about", "monthly", "0.7"),
        ("/contact", "monthly", "0.7"),
        ("/terms", "yearly", "0.3"),
        ("/privacy", "yearly", "0.3"),
        ("/refund-policy", "yearly", "0.3"),
    ]

    categories = db.execute(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.name.asc())
    ).scalars().all()
    products = (
        db.execute(
            select(Product)
            .options(joinedload(Product.images))
            .where(Product.is_active.is_(True))
            .order_by(Product.created_at.asc())
        )
      .unique()
        .scalars()
        .all()
    )

    items_xml = []
    for path, freq, priority in static_routes:
        loc = escape(f"{base_url}{path}")
        items_xml.append(
            f"<url><loc>{loc}</loc><changefreq>{freq}</changefreq><priority>{priority}</priority></url>"
        )
    for cat in categories:
        loc = escape(f"{base_url}/shop?category={cat.slug}")
        items_xml.append(
            f"<url><loc>{loc}</loc><changefreq>weekly</changefreq><priority>0.7</priority></url>"
        )
    for prod in products:
        lastmod = prod.updated_at.strftime("%Y-%m-%d")
        loc = escape(f"{base_url}/products/{prod.slug}")
        image_block = ""
        if prod.images:
            primaries = [img for img in prod.images if img.is_primary]
            primary_img = primaries[0] if primaries else prod.images[0]
            raw_path = primary_img.file_path
            img_url = raw_path if raw_path.startswith("http") else f"{base_url}{raw_path}"
            image_block = (
                f"<image:image><image:loc>{escape(img_url)}</image:loc>"
                f"<image:title>{escape(prod.name)}</image:title></image:image>"
            )
        items_xml.append(
            f"<url><loc>{loc}</loc><lastmod>{lastmod}</lastmod>"
            f"<changefreq>daily</changefreq><priority>0.8</priority>{image_block}</url>"
        )

    custom_pages = db.execute(
        select(CustomPage).where(CustomPage.status == "published").order_by(CustomPage.updated_at.desc())
    ).scalars().all()
    for cp in custom_pages:
        lastmod = cp.updated_at.strftime("%Y-%m-%d")
        loc = escape(f"{base_url}/p/{cp.slug}")
        items_xml.append(
            f"<url><loc>{loc}</loc><lastmod>{lastmod}</lastmod>"
            "<changefreq>weekly</changefreq><priority>0.7</priority></url>"
        )

    xml_doc = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
        + "\n".join(items_xml)
        + "\n</urlset>\n"
    )
    return Response(content=xml_doc, media_type="application/xml")


@router.get("/seo/robots.txt")
def get_robots_txt() -> Response:
    """Serve robots.txt disallowing admin, account, checkout, and API endpoints."""
    base_url = _resolve_public_base_url()
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "Disallow: /api/\n"
        "Disallow: /account\n"
        "Disallow: /cart\n"
        "Disallow: /checkout\n"
        "Disallow: /orders/\n"
        "Disallow: /order-confirmation/\n"
        f"Sitemap: {base_url}/sitemap.xml\n"
    )
    return Response(content=body, media_type="text/plain")

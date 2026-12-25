"""Admin CRUD, reordering, media upload, and visibility switches for homepage sections."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.cache import public_cache
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.security import sanitize_text
from app.models.homepage import HomeBanner, HomeVideo, TickerItem
from app.models.order import Coupon
from app.models.product import Product
from app.schemas.homepage import (
    HomeBannerOut,
    HomepageSettingsOut,
    HomepageSettingsUpdateIn,
    HomeVideoOut,
    ReorderIdsIn,
    TickerItemIn,
    TickerItemOut,
    TickerItemUpdateIn,
    ToggleActiveIn,
    validate_safe_link_url,
)
from app.services.media_service import (
    delete_home_media_url,
    delete_home_video_files,
    enqueue_video_conversion,
    save_staged_video_upload,
    save_validated_home_image,
)
from app.services.notification_service import ensure_utc
from app.services.order_service import get_store_settings

router = APIRouter(prefix="/admin", tags=["admin-homepage"])


def _parse_optional_dt(raw: Optional[str]) -> Optional[datetime]:
    if not raw or not raw.strip():
        return None
    cleaned = raw.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date/time format. Use ISO 8601 format.",
        ) from exc
    return ensure_utc(parsed)


def _validate_schedule(starts_at: Optional[datetime], ends_at: Optional[datetime]) -> None:
    if starts_at and ends_at and ensure_utc(ends_at) <= ensure_utc(starts_at):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date/time must be after start date/time.",
        )


def _serialize_homepage_settings(store) -> HomepageSettingsOut:
    return HomepageSettingsOut(
        home_banners_enabled=bool(store.home_banners_enabled),
        home_banner_autoplay_seconds=int(store.home_banner_autoplay_seconds or 5),
        home_banner_show_arrows=bool(store.home_banner_show_arrows),
        home_banner_show_dots=bool(store.home_banner_show_dots),
        home_ticker_enabled=bool(store.home_ticker_enabled),
        home_ticker_direction=store.home_ticker_direction or "rtl",
        home_ticker_speed_seconds=int(store.home_ticker_speed_seconds or 28),
        home_ticker_separator=store.home_ticker_separator or "•",
        home_videos_enabled=bool(store.home_videos_enabled),
        home_video_visible_count=int(store.home_video_visible_count or 5),
        home_video_autoplay_seconds=int(store.home_video_autoplay_seconds or 6),
    )


def _banner_out(b: HomeBanner) -> HomeBannerOut:
    return HomeBannerOut(
        id=b.id,
        title=b.title,
        heading=b.heading,
        subtext=b.subtext,
        button_label=b.button_label,
        button_link=b.button_link,
        desktop_image_path=b.desktop_image_path,
        mobile_image_path=b.mobile_image_path,
        alt_text=b.alt_text,
        display_order=b.display_order,
        is_active=b.is_active,
        starts_at=b.starts_at,
        ends_at=b.ends_at,
        created_at=b.created_at,
        updated_at=b.updated_at,
    )


def _is_coupon_live(coupon: Optional[Coupon], now: datetime) -> Optional[bool]:
    if not coupon:
        return None
    if not coupon.is_active:
        return False
    if coupon.valid_from and ensure_utc(coupon.valid_from) > now:
        return False
    if coupon.valid_until and ensure_utc(coupon.valid_until) < now:
        return False
    if coupon.max_redemptions is not None and coupon.redemptions_count >= coupon.max_redemptions:
        return False
    return True


def _ticker_out(t: TickerItem, now: datetime) -> TickerItemOut:
    return TickerItemOut(
        id=t.id,
        item_type=t.item_type,
        label=t.label,
        link_url=t.link_url,
        product_id=t.product_id,
        product_name=t.product.name if t.product else None,
        product_slug=t.product.slug if t.product else None,
        coupon_id=t.coupon_id,
        coupon_code=t.coupon.code if t.coupon else None,
        coupon_active_public=_is_coupon_live(t.coupon, now) if t.item_type == "coupon" else None,
        display_order=t.display_order,
        is_active=t.is_active,
        starts_at=t.starts_at,
        ends_at=t.ends_at,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


def _video_out(v: HomeVideo) -> HomeVideoOut:
    return HomeVideoOut(
        id=v.id,
        title=v.title,
        product_id=v.product_id,
        product_name=v.product.name if v.product else None,
        product_slug=v.product.slug if v.product else None,
        product_price_inr=Decimal(v.product.price_inr) if v.product else None,
        webm_path=v.webm_path,
        mp4_path=v.mp4_path,
        poster_path=v.poster_path,
        custom_poster=v.custom_poster,
        duration_seconds=v.duration_seconds,
        processing_status=v.processing_status,
        processing_error=v.processing_error,
        display_order=v.display_order,
        is_active=v.is_active,
        created_at=v.created_at,
        updated_at=v.updated_at,
    )


# ---------------------------------------------------------------------------
# Homepage section visibility & slider / ticker / video settings
# ---------------------------------------------------------------------------

@router.get("/homepage-settings", response_model=HomepageSettingsOut)
def admin_get_homepage_settings(
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomepageSettingsOut:
    return _serialize_homepage_settings(get_store_settings(db))


@router.patch(
    "/homepage-settings",
    response_model=HomepageSettingsOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_homepage_settings(
    payload: HomepageSettingsUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomepageSettingsOut:
    store = get_store_settings(db)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(store, k, v)
    store.updated_at = utcnow()
    write_audit_log(
        db,
        action="homepage.settings_update",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"updated_fields": sorted(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(store)
    public_cache.delete("public:home_banners", "public:ticker", "public:home_videos")
    return _serialize_homepage_settings(store)


# ---------------------------------------------------------------------------
# Home Banners CRUD
# ---------------------------------------------------------------------------

@router.get("/home-banners", response_model=List[HomeBannerOut])
def admin_list_home_banners(
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[HomeBannerOut]:
    rows = db.execute(
        select(HomeBanner).order_by(HomeBanner.display_order.asc(), HomeBanner.created_at.asc())
    ).scalars().all()
    return [_banner_out(b) for b in rows]


@router.post(
    "/home-banners",
    response_model=HomeBannerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def admin_create_home_banner(
    request: Request,
    title: str = Form(default=""),
    heading: str = Form(default=""),
    subtext: str = Form(default=""),
    button_label: str = Form(default=""),
    button_link: str = Form(default=""),
    alt_text: str = Form(default=""),
    is_active: bool = Form(default=True),
    starts_at: Optional[str] = Form(default=None),
    ends_at: Optional[str] = Form(default=None),
    desktop_image: UploadFile = File(...),
    mobile_image: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomeBannerOut:
    total = db.execute(select(func.count(HomeBanner.id))).scalar() or 0
    if total >= 9:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum of 9 banners allowed (recommended minimum: 3). Delete an existing banner first.",
        )

    dt_start = _parse_optional_dt(starts_at)
    dt_end = _parse_optional_dt(ends_at)
    _validate_schedule(dt_start, dt_end)

    try:
        clean_link = validate_safe_link_url(button_link) if button_link.strip() else None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    settings = get_settings()
    desktop_url, auto_mobile_url = await save_validated_home_image(
        desktop_image,
        home_upload_dir=settings.resolved_home_upload_dir,
        subdir="banners",
        max_bytes=settings.max_banner_upload_bytes,
        max_width=1920,
        max_height=1080,
        generate_mobile_variant=True,
    )
    mobile_url = auto_mobile_url
    if mobile_image and mobile_image.filename:
        custom_mob_url, _ = await save_validated_home_image(
            mobile_image,
            home_upload_dir=settings.resolved_home_upload_dir,
            subdir="banners",
            max_bytes=settings.max_banner_upload_bytes,
            max_width=900,
            max_height=1100,
            generate_mobile_variant=False,
        )
        delete_home_media_url(auto_mobile_url, settings.resolved_home_upload_dir)
        mobile_url = custom_mob_url

    max_order = db.execute(select(func.coalesce(func.max(HomeBanner.display_order), -1))).scalar()
    clean_title = sanitize_text(title)[:160] or sanitize_text(heading)[:160] or "Homepage Banner"
    banner = HomeBanner(
        title=clean_title,
        heading=sanitize_text(heading)[:200] or None,
        subtext=sanitize_text(subtext)[:400] or None,
        button_label=sanitize_text(button_label)[:80] or None,
        button_link=clean_link,
        desktop_image_path=desktop_url,
        mobile_image_path=mobile_url,
        alt_text=(sanitize_text(alt_text) or clean_title)[:255],
        display_order=int(max_order) + 1,
        is_active=is_active,
        starts_at=dt_start,
        ends_at=dt_end,
    )
    db.add(banner)
    db.flush()
    write_audit_log(
        db,
        action="homepage.banner_create",
        resource_type="home_banner",
        resource_id=str(banner.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": banner.title},
        request=request,
    )
    db.commit()
    db.refresh(banner)
    public_cache.delete("public:home_banners")
    return _banner_out(banner)


@router.patch(
    "/home-banners/{banner_id}",
    response_model=HomeBannerOut,
    dependencies=[Depends(require_csrf)],
)
async def admin_update_home_banner(
    banner_id: uuid.UUID,
    request: Request,
    title: Optional[str] = Form(default=None),
    heading: Optional[str] = Form(default=None),
    subtext: Optional[str] = Form(default=None),
    button_label: Optional[str] = Form(default=None),
    button_link: Optional[str] = Form(default=None),
    alt_text: Optional[str] = Form(default=None),
    is_active: Optional[bool] = Form(default=None),
    starts_at: Optional[str] = Form(default=None),
    ends_at: Optional[str] = Form(default=None),
    desktop_image: Optional[UploadFile] = File(default=None),
    mobile_image: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomeBannerOut:
    banner = db.get(HomeBanner, banner_id)
    if not banner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Banner not found.")

    if starts_at is not None:
        banner.starts_at = _parse_optional_dt(starts_at)
    if ends_at is not None:
        banner.ends_at = _parse_optional_dt(ends_at)
    _validate_schedule(banner.starts_at, banner.ends_at)

    if title is not None:
        banner.title = sanitize_text(title)[:160] or banner.title
    if heading is not None:
        banner.heading = sanitize_text(heading)[:200] or None
    if subtext is not None:
        banner.subtext = sanitize_text(subtext)[:400] or None
    if button_label is not None:
        banner.button_label = sanitize_text(button_label)[:80] or None
    if button_link is not None:
        try:
            banner.button_link = validate_safe_link_url(button_link) if button_link.strip() else None
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if alt_text is not None:
        banner.alt_text = sanitize_text(alt_text)[:255] or banner.title
    if is_active is not None:
        banner.is_active = is_active

    settings = get_settings()
    if desktop_image and desktop_image.filename:
        old_desktop = banner.desktop_image_path
        old_mobile = banner.mobile_image_path
        new_desktop, auto_mobile = await save_validated_home_image(
            desktop_image,
            home_upload_dir=settings.resolved_home_upload_dir,
            subdir="banners",
            max_bytes=settings.max_banner_upload_bytes,
            max_width=1920,
            max_height=1080,
            generate_mobile_variant=True,
        )
        banner.desktop_image_path = new_desktop
        delete_home_media_url(old_desktop, settings.resolved_home_upload_dir)
        if not (mobile_image and mobile_image.filename):
            banner.mobile_image_path = auto_mobile
            delete_home_media_url(old_mobile, settings.resolved_home_upload_dir)
        else:
            delete_home_media_url(auto_mobile, settings.resolved_home_upload_dir)

    if mobile_image and mobile_image.filename:
        old_mob = banner.mobile_image_path
        new_mob, _ = await save_validated_home_image(
            mobile_image,
            home_upload_dir=settings.resolved_home_upload_dir,
            subdir="banners",
            max_bytes=settings.max_banner_upload_bytes,
            max_width=900,
            max_height=1100,
            generate_mobile_variant=False,
        )
        banner.mobile_image_path = new_mob
        if old_mob != banner.desktop_image_path:
            delete_home_media_url(old_mob, settings.resolved_home_upload_dir)

    banner.updated_at = utcnow()
    write_audit_log(
        db,
        action="homepage.banner_update",
        resource_type="home_banner",
        resource_id=str(banner.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": banner.title},
        request=request,
    )
    db.commit()
    db.refresh(banner)
    public_cache.delete("public:home_banners")
    return _banner_out(banner)


@router.post(
    "/home-banners/{banner_id}/toggle",
    response_model=HomeBannerOut,
    dependencies=[Depends(require_csrf)],
)
def admin_toggle_home_banner(
    banner_id: uuid.UUID,
    payload: ToggleActiveIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomeBannerOut:
    banner = db.get(HomeBanner, banner_id)
    if not banner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Banner not found.")
    banner.is_active = payload.is_active
    banner.updated_at = utcnow()
    write_audit_log(
        db,
        action="homepage.banner_toggle",
        resource_type="home_banner",
        resource_id=str(banner.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"is_active": payload.is_active},
        request=request,
    )
    db.commit()
    db.refresh(banner)
    public_cache.delete("public:home_banners")
    return _banner_out(banner)


@router.post(
    "/home-banners/reorder",
    response_model=List[HomeBannerOut],
    dependencies=[Depends(require_csrf)],
)
def admin_reorder_home_banners(
    payload: ReorderIdsIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[HomeBannerOut]:
    rows = db.execute(select(HomeBanner)).scalars().all()
    by_id = {b.id: b for b in rows}
    order = 0
    seen = set()
    for bid in payload.item_ids:
        if bid in by_id and bid not in seen:
            by_id[bid].display_order = order
            order += 1
            seen.add(bid)
    for b in sorted(rows, key=lambda x: (x.display_order, x.created_at)):
        if b.id not in seen:
            b.display_order = order
            order += 1
    write_audit_log(
        db,
        action="homepage.banner_reorder",
        resource_type="home_banner",
        resource_id="batch",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"count": len(seen)},
        request=request,
    )
    db.commit()
    public_cache.delete("public:home_banners")
    refreshed = db.execute(
        select(HomeBanner).order_by(HomeBanner.display_order.asc(), HomeBanner.created_at.asc())
    ).scalars().all()
    return [_banner_out(b) for b in refreshed]


@router.delete(
    "/home-banners/{banner_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_home_banner(
    banner_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> dict:
    banner = db.get(HomeBanner, banner_id)
    if not banner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Banner not found.")
    settings = get_settings()
    delete_home_media_url(banner.desktop_image_path, settings.resolved_home_upload_dir)
    delete_home_media_url(banner.mobile_image_path, settings.resolved_home_upload_dir)
    title = banner.title
    db.delete(banner)
    write_audit_log(
        db,
        action="homepage.banner_delete",
        resource_type="home_banner",
        resource_id=str(banner_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": title},
        request=request,
    )
    db.commit()
    public_cache.delete("public:home_banners")
    return {"message": "Banner deleted."}


# ---------------------------------------------------------------------------
# Scrolling Ticker Items CRUD
# ---------------------------------------------------------------------------

def _validate_ticker_refs(
    db: Session,
    *,
    item_type: str,
    label: str,
    product_id: Optional[uuid.UUID],
    coupon_id: Optional[uuid.UUID],
) -> None:
    if item_type == "product":
        if not product_id or not db.get(Product, product_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select a valid product.")
    elif item_type == "coupon":
        if not coupon_id or not db.get(Coupon, coupon_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select a valid coupon.")
    else:
        if not label.strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ticker text label is required.")


@router.get("/ticker", response_model=List[TickerItemOut])
def admin_list_ticker_items(
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[TickerItemOut]:
    now = utcnow()
    rows = (
        db.execute(
            select(TickerItem)
            .options(joinedload(TickerItem.product), joinedload(TickerItem.coupon))
            .order_by(TickerItem.display_order.asc(), TickerItem.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )
    return [_ticker_out(t, now) for t in rows]


@router.post(
    "/ticker",
    response_model=TickerItemOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_create_ticker_item(
    payload: TickerItemIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> TickerItemOut:
    _validate_schedule(payload.starts_at, payload.ends_at)
    _validate_ticker_refs(
        db,
        item_type=payload.item_type,
        label=payload.label,
        product_id=payload.product_id,
        coupon_id=payload.coupon_id,
    )
    max_order = db.execute(select(func.coalesce(func.max(TickerItem.display_order), -1))).scalar()
    item = TickerItem(
        item_type=payload.item_type,
        label=payload.label,
        link_url=payload.link_url if payload.item_type in ("text", "offer") else None,
        product_id=payload.product_id if payload.item_type == "product" else None,
        coupon_id=payload.coupon_id if payload.item_type == "coupon" else None,
        display_order=int(max_order) + 1,
        is_active=payload.is_active,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
    )
    db.add(item)
    db.flush()
    write_audit_log(
        db,
        action="homepage.ticker_create",
        resource_type="ticker_item",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"item_type": item.item_type, "label": item.label},
        request=request,
    )
    db.commit()
    public_cache.delete("public:ticker")
    loaded = (
        db.execute(
            select(TickerItem)
            .options(joinedload(TickerItem.product), joinedload(TickerItem.coupon))
            .where(TickerItem.id == item.id)
        )
        .unique()
        .scalar_one()
    )
    return _ticker_out(loaded, utcnow())


@router.patch(
    "/ticker/{item_id}",
    response_model=TickerItemOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_ticker_item(
    item_id: uuid.UUID,
    payload: TickerItemUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> TickerItemOut:
    item = db.get(TickerItem, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticker item not found.")

    updates = payload.model_dump(exclude_unset=True)
    new_type = updates.get("item_type", item.item_type)
    new_label = updates.get("label", item.label)
    new_product = updates.get("product_id", item.product_id) if new_type == "product" else None
    new_coupon = updates.get("coupon_id", item.coupon_id) if new_type == "coupon" else None
    new_starts = updates.get("starts_at", item.starts_at)
    new_ends = updates.get("ends_at", item.ends_at)

    _validate_schedule(new_starts, new_ends)
    _validate_ticker_refs(
        db,
        item_type=new_type,
        label=new_label or "",
        product_id=new_product,
        coupon_id=new_coupon,
    )

    item.item_type = new_type
    item.label = new_label or ""
    item.product_id = new_product
    item.coupon_id = new_coupon
    if new_type in ("text", "offer"):
        if "link_url" in updates:
            item.link_url = updates["link_url"]
    else:
        item.link_url = None
    if "is_active" in updates:
        item.is_active = bool(updates["is_active"])
    if "starts_at" in updates:
        item.starts_at = new_starts
    if "ends_at" in updates:
        item.ends_at = new_ends
    item.updated_at = utcnow()

    write_audit_log(
        db,
        action="homepage.ticker_update",
        resource_type="ticker_item",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"updated_fields": sorted(updates.keys())},
        request=request,
    )
    db.commit()
    public_cache.delete("public:ticker")
    loaded = (
        db.execute(
            select(TickerItem)
            .options(joinedload(TickerItem.product), joinedload(TickerItem.coupon))
            .where(TickerItem.id == item.id)
        )
        .unique()
        .scalar_one()
    )
    return _ticker_out(loaded, utcnow())


@router.post(
    "/ticker/{item_id}/toggle",
    response_model=TickerItemOut,
    dependencies=[Depends(require_csrf)],
)
def admin_toggle_ticker_item(
    item_id: uuid.UUID,
    payload: ToggleActiveIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> TickerItemOut:
    item = db.get(TickerItem, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticker item not found.")
    item.is_active = payload.is_active
    item.updated_at = utcnow()
    write_audit_log(
        db,
        action="homepage.ticker_toggle",
        resource_type="ticker_item",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"is_active": payload.is_active},
        request=request,
    )
    db.commit()
    public_cache.delete("public:ticker")
    loaded = (
        db.execute(
            select(TickerItem)
            .options(joinedload(TickerItem.product), joinedload(TickerItem.coupon))
            .where(TickerItem.id == item.id)
        )
        .unique()
        .scalar_one()
    )
    return _ticker_out(loaded, utcnow())


@router.post(
    "/ticker/reorder",
    response_model=List[TickerItemOut],
    dependencies=[Depends(require_csrf)],
)
def admin_reorder_ticker_items(
    payload: ReorderIdsIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[TickerItemOut]:
    rows = db.execute(select(TickerItem)).scalars().all()
    by_id = {t.id: t for t in rows}
    order = 0
    seen = set()
    for tid in payload.item_ids:
        if tid in by_id and tid not in seen:
            by_id[tid].display_order = order
            order += 1
            seen.add(tid)
    for t in sorted(rows, key=lambda x: (x.display_order, x.created_at)):
        if t.id not in seen:
            t.display_order = order
            order += 1
    write_audit_log(
        db,
        action="homepage.ticker_reorder",
        resource_type="ticker_item",
        resource_id="batch",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"count": len(seen)},
        request=request,
    )
    db.commit()
    public_cache.delete("public:ticker")
    return admin_list_ticker_items(principal, db)


@router.delete(
    "/ticker/{item_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_ticker_item(
    item_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> dict:
    item = db.get(TickerItem, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticker item not found.")
    label = item.label or item.item_type
    db.delete(item)
    write_audit_log(
        db,
        action="homepage.ticker_delete",
        resource_type="ticker_item",
        resource_id=str(item_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"label": label},
        request=request,
    )
    db.commit()
    public_cache.delete("public:ticker")
    return {"message": "Ticker item deleted."}


# Helper pickers for Ticker/Video dropdowns (readable by homepage.manage even without products.read/coupons.manage)
@router.get("/homepage-options")
def admin_homepage_picker_options(
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> dict:
    """Return live products and existing coupons for ticker/video selector dropdowns."""
    now = utcnow()
    products = db.execute(
        select(Product).where(Product.is_active.is_(True)).order_by(Product.name.asc())
    ).scalars().all()
    coupons = db.execute(select(Coupon).order_by(Coupon.created_at.desc())).scalars().all()
    return {
        "products": [
            {"id": str(p.id), "name": p.name, "slug": p.slug, "price_inr": str(p.price_inr)}
            for p in products
        ],
        "coupons": [
            {
                "id": str(c.id),
                "code": c.code,
                "description": c.description,
                "is_live": bool(_is_coupon_live(c, now)),
            }
            for c in coupons
        ],
    }


# ---------------------------------------------------------------------------
# Home Videos CRUD + background conversion + retry
# ---------------------------------------------------------------------------

@router.get("/home-videos", response_model=List[HomeVideoOut])
def admin_list_home_videos(
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[HomeVideoOut]:
    rows = (
        db.execute(
            select(HomeVideo)
            .options(joinedload(HomeVideo.product))
            .order_by(HomeVideo.display_order.asc(), HomeVideo.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )
    return [_video_out(v) for v in rows]


@router.post(
    "/home-videos",
    response_model=HomeVideoOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def admin_create_home_video(
    request: Request,
    title: str = Form(...),
    product_id: Optional[str] = Form(default=None),
    is_active: bool = Form(default=True),
    video: UploadFile = File(...),
    poster: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomeVideoOut:
    clean_title = sanitize_text(title)[:160]
    if not clean_title:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Video title is required.")

    parsed_prod_id: Optional[uuid.UUID] = None
    if product_id and product_id.strip():
        try:
            parsed_prod_id = uuid.UUID(product_id.strip())
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid product ID.") from exc
        if not db.get(Product, parsed_prod_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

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

    max_order = db.execute(select(func.coalesce(func.max(HomeVideo.display_order), -1))).scalar()
    item = HomeVideo(
        title=clean_title,
        product_id=parsed_prod_id,
        source_path=str(staged_source),
        poster_path=poster_url,
        custom_poster=has_custom_poster,
        processing_status="uploading",
        display_order=int(max_order) + 1,
        is_active=is_active,
    )
    db.add(item)
    db.flush()
    write_audit_log(
        db,
        action="homepage.video_upload",
        resource_type="home_video",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": item.title},
        request=request,
    )
    db.commit()

    # Queue sequential FFmpeg conversion (one video at a time)
    enqueue_video_conversion(item.id)

    loaded = (
        db.execute(
            select(HomeVideo).options(joinedload(HomeVideo.product)).where(HomeVideo.id == item.id)
        )
        .unique()
        .scalar_one()
    )
    return _video_out(loaded)


@router.patch(
    "/home-videos/{video_id}",
    response_model=HomeVideoOut,
    dependencies=[Depends(require_csrf)],
)
async def admin_update_home_video(
    video_id: uuid.UUID,
    request: Request,
    title: Optional[str] = Form(default=None),
    product_id: Optional[str] = Form(default=None),
    is_active: Optional[bool] = Form(default=None),
    video: Optional[UploadFile] = File(default=None),
    poster: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomeVideoOut:
    item = db.get(HomeVideo, video_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")

    if title is not None:
        cleaned = sanitize_text(title)[:160]
        if cleaned:
            item.title = cleaned
    if product_id is not None:
        if not product_id.strip():
            item.product_id = None
        else:
            try:
                pid = uuid.UUID(product_id.strip())
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid product ID.") from exc
            if not db.get(Product, pid):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
            item.product_id = pid
    if is_active is not None:
        item.is_active = is_active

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
        action="homepage.video_update",
        resource_type="home_video",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": item.title, "replaced_video": should_reconvert},
        request=request,
    )
    db.commit()
    public_cache.delete("public:home_videos")

    if should_reconvert:
        enqueue_video_conversion(item.id)

    loaded = (
        db.execute(
            select(HomeVideo).options(joinedload(HomeVideo.product)).where(HomeVideo.id == item.id)
        )
        .unique()
        .scalar_one()
    )
    return _video_out(loaded)


@router.post(
    "/home-videos/{video_id}/toggle",
    response_model=HomeVideoOut,
    dependencies=[Depends(require_csrf)],
)
def admin_toggle_home_video(
    video_id: uuid.UUID,
    payload: ToggleActiveIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomeVideoOut:
    item = db.get(HomeVideo, video_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found.")
    item.is_active = payload.is_active
    item.updated_at = utcnow()
    write_audit_log(
        db,
        action="homepage.video_toggle",
        resource_type="home_video",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"is_active": payload.is_active},
        request=request,
    )
    db.commit()
    public_cache.delete("public:home_videos")
    loaded = (
        db.execute(
            select(HomeVideo).options(joinedload(HomeVideo.product)).where(HomeVideo.id == item.id)
        )
        .unique()
        .scalar_one()
    )
    return _video_out(loaded)


@router.post(
    "/home-videos/{video_id}/retry",
    response_model=HomeVideoOut,
    dependencies=[Depends(require_csrf)],
)
def admin_retry_home_video(
    video_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> HomeVideoOut:
    item = db.get(HomeVideo, video_id)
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
        action="homepage.video_retry",
        resource_type="home_video",
        resource_id=str(item.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": item.title},
        request=request,
    )
    db.commit()
    enqueue_video_conversion(item.id)
    loaded = (
        db.execute(
            select(HomeVideo).options(joinedload(HomeVideo.product)).where(HomeVideo.id == item.id)
        )
        .unique()
        .scalar_one()
    )
    return _video_out(loaded)


@router.post(
    "/home-videos/reorder",
    response_model=List[HomeVideoOut],
    dependencies=[Depends(require_csrf)],
)
def admin_reorder_home_videos(
    payload: ReorderIdsIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[HomeVideoOut]:
    rows = db.execute(select(HomeVideo)).scalars().all()
    by_id = {v.id: v for v in rows}
    order = 0
    seen = set()
    for vid in payload.item_ids:
        if vid in by_id and vid not in seen:
            by_id[vid].display_order = order
            order += 1
            seen.add(vid)
    for v in sorted(rows, key=lambda x: (x.display_order, x.created_at)):
        if v.id not in seen:
            v.display_order = order
            order += 1
    write_audit_log(
        db,
        action="homepage.video_reorder",
        resource_type="home_video",
        resource_id="batch",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"count": len(seen)},
        request=request,
    )
    db.commit()
    public_cache.delete("public:home_videos")
    return admin_list_home_videos(principal, db)


@router.delete(
    "/home-videos/{video_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_home_video(
    video_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> dict:
    item = db.get(HomeVideo, video_id)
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
    title = item.title
    db.delete(item)
    write_audit_log(
        db,
        action="homepage.video_delete",
        resource_type="home_video",
        resource_id=str(video_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"title": title},
        request=request,
    )
    db.commit()
    public_cache.delete("public:home_videos")
    return {"message": "Video and associated files deleted."}

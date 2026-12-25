"""Admin CRUD, scheduling, toggle, and banner upload endpoints for Festival Themes."""

from __future__ import annotations

import json
import re
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.cache import public_cache
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.models.festival import FestivalTheme
from app.schemas.festival import (
    FestivalThemeAdminOut,
    FestivalThemeCreateIn,
    FestivalThemeUpdateIn,
)
from app.services.media_service import delete_home_media_url, save_validated_home_image
from app.services.notification_service import ensure_utc

router = APIRouter(prefix="/admin/festivals", tags=["admin-festivals"])

CACHE_KEY_ACTIVE_FESTIVAL = "public:active_festival"


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:72] or f"festival-{uuid.uuid4().hex[:6]}"


def _is_live(fest: FestivalTheme, now) -> bool:
    if not fest.is_active:
        return False
    if fest.starts_at and ensure_utc(fest.starts_at) > now:
        return False
    if fest.ends_at and ensure_utc(fest.ends_at) < now:
        return False
    return True


def _serialize_admin(fest: FestivalTheme, now) -> FestivalThemeAdminOut:
    data = FestivalThemeAdminOut.model_validate(fest)
    data.is_live_now = _is_live(fest, now)
    return data


def _parse_json_payload(raw: str, model_cls):
    try:
        parsed = json.loads(raw)
        return model_cls.model_validate(parsed)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


def _validate_schedule_window(starts_at, ends_at) -> None:
    if starts_at and ends_at and ensure_utc(ends_at) < ensure_utc(starts_at):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date must be on or after the start date.",
        )


@router.get("", response_model=List[FestivalThemeAdminOut])
def admin_list_festivals(
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[FestivalThemeAdminOut]:
    now = utcnow()
    rows = (
        db.execute(
            select(FestivalTheme).order_by(
                FestivalTheme.is_active.desc(),
                FestivalTheme.priority.desc(),
                FestivalTheme.name.asc(),
            )
        )
        .scalars()
        .all()
    )
    return [_serialize_admin(f, now) for f in rows]


@router.post(
    "",
    response_model=FestivalThemeAdminOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def admin_create_festival(
    request: Request,
    payload: str = Form(...),
    banner_image: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> FestivalThemeAdminOut:
    data: FestivalThemeCreateIn = _parse_json_payload(payload, FestivalThemeCreateIn)
    _validate_schedule_window(data.starts_at, data.ends_at)

    slug = data.slug or _slugify(data.name)
    exists = db.execute(select(FestivalTheme.id).where(FestivalTheme.slug == slug)).first()
    if exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A festival theme with slug '{slug}' already exists.",
        )

    banner_url: Optional[str] = None
    settings = get_settings()
    if banner_image and banner_image.filename:
        banner_url, _ = await save_validated_home_image(
            banner_image,
            home_upload_dir=settings.resolved_home_upload_dir,
            subdir="banners",
            max_bytes=settings.max_banner_upload_bytes,
            max_width=1920,
            max_height=720,
            generate_mobile_variant=False,
        )

    fest = FestivalTheme(
        slug=slug,
        name=data.name,
        greeting_text=data.greeting_text,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        is_active=data.is_active,
        priority=data.priority,
        primary_color=data.primary_color,
        accent_color=data.accent_color,
        surface_tint=data.surface_tint,
        banner_bg_color=data.banner_bg_color,
        banner_text_color=data.banner_text_color,
        effect_type=data.effect_type,
        effect_intensity=data.effect_intensity,
        snow_pile_enabled=data.snow_pile_enabled,
        corner_art=data.corner_art,
        banner_image_path=banner_url,
        offer_label=data.offer_label,
        offer_link=data.offer_link,
        is_builtin=False,
    )
    db.add(fest)
    db.flush()
    write_audit_log(
        db,
        action="festival.create",
        resource_type="festival_theme",
        resource_id=str(fest.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": fest.slug, "name": fest.name, "is_active": fest.is_active},
        request=request,
    )
    db.commit()
    db.refresh(fest)
    public_cache.delete(CACHE_KEY_ACTIVE_FESTIVAL)
    return _serialize_admin(fest, utcnow())


@router.patch(
    "/{festival_id}",
    response_model=FestivalThemeAdminOut,
    dependencies=[Depends(require_csrf)],
)
async def admin_update_festival(
    festival_id: uuid.UUID,
    request: Request,
    payload: str = Form(...),
    banner_image: Optional[UploadFile] = File(default=None),
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> FestivalThemeAdminOut:
    fest = db.get(FestivalTheme, festival_id)
    if not fest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Festival theme not found.")

    data: FestivalThemeUpdateIn = _parse_json_payload(payload, FestivalThemeUpdateIn)
    updates = data.model_dump(exclude_unset=True)
    remove_banner = updates.pop("remove_banner_image", False)

    next_start = updates.get("starts_at", fest.starts_at)
    next_end = updates.get("ends_at", fest.ends_at)
    _validate_schedule_window(next_start, next_end)

    for key, val in updates.items():
        setattr(fest, key, val)

    settings = get_settings()
    if remove_banner and fest.banner_image_path:
        old_url = fest.banner_image_path
        fest.banner_image_path = None
        delete_home_media_url(old_url, settings.resolved_home_upload_dir)

    if banner_image and banner_image.filename:
        old_url = fest.banner_image_path
        new_url, _ = await save_validated_home_image(
            banner_image,
            home_upload_dir=settings.resolved_home_upload_dir,
            subdir="banners",
            max_bytes=settings.max_banner_upload_bytes,
            max_width=1920,
            max_height=720,
            generate_mobile_variant=False,
        )
        fest.banner_image_path = new_url
        if old_url:
            delete_home_media_url(old_url, settings.resolved_home_upload_dir)

    fest.updated_at = utcnow()
    write_audit_log(
        db,
        action="festival.update",
        resource_type="festival_theme",
        resource_id=str(fest.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": fest.slug, "updated_fields": sorted(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(fest)
    public_cache.delete(CACHE_KEY_ACTIVE_FESTIVAL)
    return _serialize_admin(fest, utcnow())


@router.post(
    "/{festival_id}/toggle",
    response_model=FestivalThemeAdminOut,
    dependencies=[Depends(require_csrf)],
)
def admin_toggle_festival(
    festival_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> FestivalThemeAdminOut:
    fest = db.get(FestivalTheme, festival_id)
    if not fest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Festival theme not found.")

    fest.is_active = not fest.is_active
    fest.updated_at = utcnow()
    write_audit_log(
        db,
        action="festival.toggle",
        resource_type="festival_theme",
        resource_id=str(fest.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": fest.slug, "is_active": fest.is_active},
        request=request,
    )
    db.commit()
    db.refresh(fest)
    public_cache.delete(CACHE_KEY_ACTIVE_FESTIVAL)
    return _serialize_admin(fest, utcnow())


@router.delete(
    "/{festival_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_festival(
    festival_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> dict:
    fest = db.get(FestivalTheme, festival_id)
    if not fest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Festival theme not found.")

    settings = get_settings()
    banner_url = fest.banner_image_path
    slug = fest.slug
    name = fest.name
    db.delete(fest)
    write_audit_log(
        db,
        action="festival.delete",
        resource_type="festival_theme",
        resource_id=str(festival_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": slug, "name": name},
        request=request,
    )
    db.commit()
    if banner_url:
        delete_home_media_url(banner_url, settings.resolved_home_upload_dir)
    public_cache.delete(CACHE_KEY_ACTIVE_FESTIVAL)
    return {"message": f"Festival theme '{name}' deleted."}

"""Admin CRUD, draft/publish, duplicate, preview, and media upload endpoints for Page Builder."""

from __future__ import annotations

import json
import uuid
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.cache import public_cache
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.models.page import CustomPage
from app.schemas.page import (
    CustomPageAdminOut,
    CustomPageCreateIn,
    CustomPageUpdateIn,
    PublicCustomPageOut,
)
from app.services.media_service import save_validated_home_image

router = APIRouter(prefix="/admin/pages", tags=["admin-pages"])

CACHE_KEY_MENU = "public:pages:menu"


def _invalidate_page_cache(slug: str | None = None) -> None:
    public_cache.delete(CACHE_KEY_MENU)
    if slug:
        public_cache.delete(f"public:pages:{slug}")


def _serialize_admin(page: CustomPage) -> CustomPageAdminOut:
    try:
        draft_blocks = json.loads(page.draft_blocks_json or "[]")
    except json.JSONDecodeError:
        draft_blocks = []
    has_unpublished = (
        page.status == "published"
        and (page.published_blocks_json or "[]") != (page.draft_blocks_json or "[]")
    )
    return CustomPageAdminOut(
        id=page.id,
        title=page.title,
        slug=page.slug,
        status=page.status,
        show_in_menu=page.show_in_menu,
        menu_label=page.menu_label,
        menu_order=page.menu_order,
        seo_title=page.seo_title,
        seo_description=page.seo_description,
        blocks=draft_blocks,
        has_unpublished_changes=has_unpublished,
        published_at=page.published_at,
        created_at=page.created_at,
        updated_at=page.updated_at,
    )


@router.get("", response_model=List[CustomPageAdminOut])
def admin_list_pages(
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> List[CustomPageAdminOut]:
    rows = (
        db.execute(
            select(CustomPage).order_by(CustomPage.menu_order.asc(), CustomPage.updated_at.desc())
        )
        .scalars()
        .all()
    )
    return [_serialize_admin(p) for p in rows]


@router.get("/{page_id}", response_model=CustomPageAdminOut)
def admin_get_page(
    page_id: uuid.UUID,
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> CustomPageAdminOut:
    page = db.get(CustomPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")
    return _serialize_admin(page)


@router.get("/{page_id}/preview", response_model=PublicCustomPageOut)
def admin_preview_page(
    page_id: uuid.UUID,
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> PublicCustomPageOut:
    page = db.get(CustomPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")
    try:
        blocks = json.loads(page.draft_blocks_json or "[]")
    except json.JSONDecodeError:
        blocks = []
    return PublicCustomPageOut(
        slug=page.slug,
        title=page.title,
        seo_title=page.seo_title or f"{page.title} | Karnatik Organics",
        seo_description=page.seo_description or "",
        blocks=blocks,
        published_at=page.published_at,
        is_preview=True,
    )


@router.post(
    "",
    response_model=CustomPageAdminOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_create_page(
    payload: CustomPageCreateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> CustomPageAdminOut:
    exists = db.execute(select(CustomPage.id).where(CustomPage.slug == payload.slug)).first()
    if exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A page with URL slug '{payload.slug}' already exists.",
        )

    blocks_json = json.dumps([b.model_dump(mode="json") for b in payload.blocks])
    page = CustomPage(
        title=payload.title,
        slug=payload.slug,
        status="draft",
        show_in_menu=payload.show_in_menu,
        menu_label=payload.menu_label or payload.title[:60],
        menu_order=payload.menu_order,
        seo_title=payload.seo_title,
        seo_description=payload.seo_description,
        draft_blocks_json=blocks_json,
    )
    db.add(page)
    db.flush()
    write_audit_log(
        db,
        action="page.create",
        resource_type="custom_page",
        resource_id=str(page.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": page.slug, "title": page.title},
        request=request,
    )
    db.commit()
    db.refresh(page)
    return _serialize_admin(page)


@router.patch(
    "/{page_id}",
    response_model=CustomPageAdminOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_page(
    page_id: uuid.UUID,
    payload: CustomPageUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> CustomPageAdminOut:
    page = db.get(CustomPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    old_slug = page.slug
    updates = payload.model_dump(exclude_unset=True)
    if "slug" in updates and updates["slug"] and updates["slug"] != page.slug:
        conflict = db.execute(
            select(CustomPage.id).where(
                CustomPage.id != page.id,
                CustomPage.slug == updates["slug"],
            )
        ).first()
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A page with URL slug '{updates['slug']}' already exists.",
            )

    if "blocks" in updates:
        raw_blocks = payload.blocks or []
        page.draft_blocks_json = json.dumps([b.model_dump(mode="json") for b in raw_blocks])
        updates.pop("blocks")

    for key, val in updates.items():
        setattr(page, key, val)

    page.updated_at = utcnow()
    write_audit_log(
        db,
        action="page.update",
        resource_type="custom_page",
        resource_id=str(page.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": page.slug, "updated_fields": sorted(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(page)
    _invalidate_page_cache(old_slug)
    _invalidate_page_cache(page.slug)
    return _serialize_admin(page)


@router.post(
    "/{page_id}/publish",
    response_model=CustomPageAdminOut,
    dependencies=[Depends(require_csrf)],
)
def admin_publish_page(
    page_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> CustomPageAdminOut:
    page = db.get(CustomPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    page.published_blocks_json = page.draft_blocks_json
    page.status = "published"
    page.published_at = utcnow()
    page.updated_at = utcnow()
    write_audit_log(
        db,
        action="page.publish",
        resource_type="custom_page",
        resource_id=str(page.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": page.slug},
        request=request,
    )
    db.commit()
    db.refresh(page)
    _invalidate_page_cache(page.slug)
    return _serialize_admin(page)


@router.post(
    "/{page_id}/unpublish",
    response_model=CustomPageAdminOut,
    dependencies=[Depends(require_csrf)],
)
def admin_unpublish_page(
    page_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> CustomPageAdminOut:
    page = db.get(CustomPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    page.status = "draft"
    page.updated_at = utcnow()
    write_audit_log(
        db,
        action="page.unpublish",
        resource_type="custom_page",
        resource_id=str(page.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": page.slug},
        request=request,
    )
    db.commit()
    db.refresh(page)
    _invalidate_page_cache(page.slug)
    return _serialize_admin(page)


@router.post(
    "/{page_id}/duplicate",
    response_model=CustomPageAdminOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_duplicate_page(
    page_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> CustomPageAdminOut:
    orig = db.get(CustomPage, page_id)
    if not orig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    new_slug = f"{orig.slug[:100]}-copy-{uuid.uuid4().hex[:5]}"
    copy = CustomPage(
        title=f"{orig.title} (Copy)"[:160],
        slug=new_slug,
        status="draft",
        show_in_menu=False,
        menu_label=orig.menu_label,
        menu_order=orig.menu_order + 1,
        seo_title=orig.seo_title,
        seo_description=orig.seo_description,
        draft_blocks_json=orig.draft_blocks_json,
    )
    db.add(copy)
    db.flush()
    write_audit_log(
        db,
        action="page.duplicate",
        resource_type="custom_page",
        resource_id=str(copy.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"source_id": str(orig.id), "slug": copy.slug},
        request=request,
    )
    db.commit()
    db.refresh(copy)
    return _serialize_admin(copy)


@router.delete(
    "/{page_id}",
    dependencies=[Depends(require_csrf)],
)
def admin_delete_page(
    page_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
    db: Session = Depends(get_db),
) -> dict:
    page = db.get(CustomPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    slug = page.slug
    title = page.title
    db.delete(page)
    write_audit_log(
        db,
        action="page.delete",
        resource_type="custom_page",
        resource_id=str(page_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"slug": slug, "title": title},
        request=request,
    )
    db.commit()
    _invalidate_page_cache(slug)
    return {"message": f"Page '{title}' deleted."}


@router.post(
    "/media/image",
    dependencies=[Depends(require_csrf)],
)
async def admin_upload_page_image(
    file: UploadFile = File(...),
    _principal: AdminPrincipal = Depends(require_permission("homepage.manage")),
) -> dict:
    """Validate, strip EXIF, resize, and save a WebP image for use inside page builder blocks."""
    settings = get_settings()
    desktop_url, _ = await save_validated_home_image(
        file,
        home_upload_dir=settings.resolved_home_upload_dir,
        subdir="banners",
        max_bytes=settings.max_banner_upload_bytes,
        max_width=1920,
        max_height=1440,
        generate_mobile_variant=False,
    )
    return {"url": desktop_url}

"""Admin store settings, contact inbox, and security audit log viewer."""

from decimal import Decimal
import io
from pathlib import Path
from typing import List
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.cache import public_cache
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.models.operations import AuditLog, ContactMessage
from app.schemas.admin import AuditLogOut, PublicStoreInfoOut, StoreSettingsUpdateIn
from app.services.media_service import ALLOWED_IMAGE_EXTENSIONS, HEIF_AVAILABLE, _convert_image_bytes_to_webp
from app.services.notification_service import ensure_utc
from app.services.order_service import get_store_settings
from app.services.report_service import serialize_store_info

router = APIRouter(prefix="/admin", tags=["admin-settings"])


@router.get("/settings", response_model=PublicStoreInfoOut)
def admin_get_settings(
    _principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    row = get_store_settings(db)
    app_settings = get_settings()
    return serialize_store_info(
        row,
        payment_gateway_enabled=app_settings.payment_gateway_enabled,
        include_admin_secrets=True,
    )


@router.patch("/settings", response_model=PublicStoreInfoOut, dependencies=[Depends(require_csrf)])
def admin_update_settings(
    payload: StoreSettingsUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    row = get_store_settings(db)
    updates = payload.model_dump(exclude_unset=True)
    branding_keys = {"brand_primary_hex", "brand_hover_hex", "tagline"}
    if any(k in updates for k in branding_keys) and principal.role_name != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Admin can change website theme colours or branding.",
        )
    new_min = updates.get("crm_reminder_min_days", row.crm_reminder_min_days)
    new_max = updates.get("crm_reminder_max_days", row.crm_reminder_max_days)
    if new_max <= new_min:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CRM max reminder days must be greater than min reminder days.",
        )
    new_start = updates.get("promo_starts_at", row.promo_starts_at)
    new_end = updates.get("promo_ends_at", row.promo_ends_at)
    if new_start and new_end and ensure_utc(new_end) <= ensure_utc(new_start):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Top offer end time must be after start time.",
        )
    for k, v in updates.items():
        setattr(row, k, v)
    if any(k in updates for k in ("business_name", "tagline", "brand_primary_hex", "brand_hover_hex")):
        row.branding_version = int(getattr(row, "branding_version", 1) or 1) + 1
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="settings.update",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"updated_fields": sorted(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(row)
    public_cache.delete("public:store_info")
    return admin_get_settings(principal, db)


async def _save_branding_asset(
    upload: UploadFile,
    *,
    prefix: str,
    max_width: int,
    max_height: int,
    allow_ico: bool = False,
) -> str:
    """Validate and store branding assets safely under /media/home/branding/."""
    app_settings = get_settings()
    filename = (upload.filename or "").strip()
    suffix = Path(filename).suffix.lower()
    allowed = set(ALLOWED_IMAGE_EXTENSIONS)
    if allow_ico:
        allowed.add(".ico")
    if suffix not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed: JPG, PNG, WebP, HEIC" + (", ICO." if allow_ico else "."),
        )
    if suffix in {".heic", ".heif"} and not HEIF_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="HEIC conversion requires pillow-heif on the server. Upload PNG, JPG, or WebP.",
        )

    max_bytes = min(app_settings.max_upload_bytes, 5 * 1024 * 1024)
    raw = await upload.read(max_bytes + 1)
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Branding image exceeds the 5 MB limit.",
        )

    branding_dir = (app_settings.resolved_home_upload_dir / "branding").resolve()
    branding_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{prefix}-{uuid.uuid4().hex}"

    if suffix == ".ico":
        if len(raw) < 6 or raw[:4] != b"\x00\x00\x01\x00":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid ICO file header.")
        target = branding_dir / f"{stem}.ico"
        target.write_bytes(raw)
        return f"/media/home/branding/{target.name}"

    if prefix == "favicon":
        # Save clean square PNG favicon (best Google Search & browser compatibility)
        try:
            with Image.open(io.BytesIO(raw)) as img:
                img = ImageOps.exif_transpose(img)
                img.load()
                cleaned = img.convert("RGBA")
                cleaned.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
                size = max(cleaned.width, cleaned.height)
                canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                canvas.paste(cleaned, ((size - cleaned.width) // 2, (size - cleaned.height) // 2))
                target = branding_dir / f"{stem}.png"
                canvas.save(target, format="PNG", optimize=True)
                return f"/media/home/branding/{target.name}"
        except (UnidentifiedImageError, OSError, ValueError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or corrupted image file.")

    try:
        target = branding_dir / f"{stem}.webp"
        _convert_image_bytes_to_webp(
            raw,
            target,
            max_width=max_width,
            max_height=max_height,
            quality=90,
        )
        return f"/media/home/branding/{target.name}"
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or corrupted image file.")


def _require_super_admin_branding(principal: AdminPrincipal) -> None:
    if principal.role_name != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Admin can change website theme colours, logo, favicon, or OG image.",
        )


@router.post("/settings/branding/logo", response_model=PublicStoreInfoOut, dependencies=[Depends(require_csrf)])
async def admin_upload_logo(
    request: Request,
    file: UploadFile = File(...),
    principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    """Upload a new main website logo while preserving the previous logo for restore."""
    _require_super_admin_branding(principal)
    url = await _save_branding_asset(file, prefix="logo", max_width=800, max_height=400)
    row = get_store_settings(db)
    if row.logo_url and row.logo_url != url:
        row.previous_logo_url = row.logo_url
    row.logo_url = url
    row.branding_version = int(getattr(row, "branding_version", 1) or 1) + 1
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="branding.logo_update",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"logo_url": url},
        request=request,
    )
    db.commit()
    public_cache.delete("public:store_info")
    return admin_get_settings(principal, db)


@router.post("/settings/branding/logo/restore", response_model=PublicStoreInfoOut, dependencies=[Depends(require_csrf)])
def admin_restore_logo(
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    """Restore the previously uploaded main logo."""
    _require_super_admin_branding(principal)
    row = get_store_settings(db)
    if not row.previous_logo_url:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No previous logo is available to restore.")
    current = row.logo_url
    row.logo_url = row.previous_logo_url
    row.previous_logo_url = current
    row.branding_version = int(getattr(row, "branding_version", 1) or 1) + 1
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="branding.logo_restore",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"logo_url": row.logo_url},
        request=request,
    )
    db.commit()
    public_cache.delete("public:store_info")
    return admin_get_settings(principal, db)


@router.delete("/settings/branding/logo", response_model=PublicStoreInfoOut, dependencies=[Depends(require_csrf)])
def admin_remove_logo(
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    """Clear custom logo back to default built-in brand logo."""
    _require_super_admin_branding(principal)
    row = get_store_settings(db)
    if row.logo_url:
        row.previous_logo_url = row.logo_url
    row.logo_url = None
    row.branding_version = int(getattr(row, "branding_version", 1) or 1) + 1
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="branding.logo_remove",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        request=request,
    )
    db.commit()
    public_cache.delete("public:store_info")
    return admin_get_settings(principal, db)


@router.post("/settings/branding/favicon", response_model=PublicStoreInfoOut, dependencies=[Depends(require_csrf)])
async def admin_upload_favicon(
    request: Request,
    file: UploadFile = File(...),
    principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    """Upload an independent browser/Google search favicon (never alters main logo)."""
    _require_super_admin_branding(principal)
    url = await _save_branding_asset(file, prefix="favicon", max_width=512, max_height=512, allow_ico=True)
    row = get_store_settings(db)
    row.favicon_url = url
    row.branding_version = int(getattr(row, "branding_version", 1) or 1) + 1
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="branding.favicon_update",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"favicon_url": url},
        request=request,
    )
    db.commit()
    public_cache.delete("public:store_info")
    return admin_get_settings(principal, db)


@router.post("/settings/branding/og-image", response_model=PublicStoreInfoOut, dependencies=[Depends(require_csrf)])
async def admin_upload_og_image(
    request: Request,
    file: UploadFile = File(...),
    principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    """Upload the social sharing preview image (og:image / twitter:image)."""
    _require_super_admin_branding(principal)
    url = await _save_branding_asset(file, prefix="og", max_width=1200, max_height=630)
    row = get_store_settings(db)
    row.og_image_url = url
    row.branding_version = int(getattr(row, "branding_version", 1) or 1) + 1
    row.updated_at = utcnow()
    write_audit_log(
        db,
        action="branding.og_image_update",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"og_image_url": url},
        request=request,
    )
    db.commit()
    public_cache.delete("public:store_info")
    return admin_get_settings(principal, db)


@router.get("/audit-logs", response_model=List[AuditLogOut])
def admin_list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _principal: AdminPrincipal = Depends(require_permission("audit.read")),
    db: Session = Depends(get_db),
) -> List[AuditLogOut]:
    rows = db.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    ).scalars().all()
    return [
        AuditLogOut(
            id=r.id,
            actor_user_id=r.actor_user_id,
            actor_role=r.actor_role,
            action=r.action,
            resource_type=r.resource_type,
            resource_id=r.resource_id,
            details=r.details,
            ip_address=r.ip_address,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/contact-messages")
def admin_list_contact_messages(
    limit: int = Query(default=100, ge=1, le=500),
    _principal: AdminPrincipal = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> list:
    rows = db.execute(
        select(ContactMessage).order_by(ContactMessage.created_at.desc()).limit(limit)
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "email": r.email,
            "phone": r.phone,
            "subject": r.subject,
            "message": r.message,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]

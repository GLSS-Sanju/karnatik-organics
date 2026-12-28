"""Super-admin database backup management, download, and monthly schedule endpoints."""

from datetime import datetime
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, get_current_admin, require_csrf, write_audit_log
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.rate_limit import rate_limiter
from app.models.backup import BackupRun
from app.services.backup_service import create_database_backup, safe_backup_path
from app.services.order_service import get_store_settings

router = APIRouter(prefix="/admin/backups", tags=["admin-backups"])


def _require_super_admin(principal: AdminPrincipal = Depends(get_current_admin)) -> AdminPrincipal:
    if get_settings().admin_2fa_enforced and not principal.admin_user.totp_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="TOTP 2FA enrollment is required before accessing database backups.",
        )
    if principal.role_name != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Administrators can manage database backups.",
        )
    return principal


class BackupSettingsOut(BaseModel):
    backup_enabled: bool
    backup_day_of_month: int
    backup_recipient_email: str
    backup_retention_count: int
    backup_last_run_at: Optional[datetime] = None
    smtp_configured: bool


class BackupSettingsPatchIn(BaseModel):
    backup_enabled: bool
    backup_day_of_month: int = Field(ge=1, le=28)
    backup_recipient_email: str = Field(default="", max_length=255)
    backup_retention_count: int = Field(default=6, ge=1, le=36)

    @field_validator("backup_recipient_email")
    @classmethod
    def validate_optional_email(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not cleaned:
            return ""
        # Use Pydantic EmailStr validation for non-empty addresses.
        from pydantic import TypeAdapter

        return str(TypeAdapter(EmailStr).validate_python(cleaned))


class BackupRunIn(BaseModel):
    send_email: bool = True
    recipient_email: str = Field(default="", max_length=255)

    @field_validator("recipient_email")
    @classmethod
    def validate_optional_email(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not cleaned:
            return ""
        from pydantic import TypeAdapter

        return str(TypeAdapter(EmailStr).validate_python(cleaned))


class BackupRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trigger_type: str
    engine: str
    filename: str
    file_size_bytes: int
    sha256_checksum: str
    status: str
    email_sent: bool
    email_recipient: Optional[str] = None
    email_note: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime


@router.get("", response_model=List[BackupRunOut])
def list_backups(
    limit: int = 30,
    _principal: AdminPrincipal = Depends(_require_super_admin),
    db: Session = Depends(get_db),
) -> List[BackupRunOut]:
    safe_limit = max(1, min(int(limit), 100))
    rows = (
        db.execute(select(BackupRun).order_by(BackupRun.created_at.desc()).limit(safe_limit))
        .scalars()
        .all()
    )
    return [BackupRunOut.model_validate(r) for r in rows]


@router.get("/settings", response_model=BackupSettingsOut)
def get_backup_settings(
    _principal: AdminPrincipal = Depends(_require_super_admin),
    db: Session = Depends(get_db),
) -> BackupSettingsOut:
    cfg = get_store_settings(db)
    return BackupSettingsOut(
        backup_enabled=bool(cfg.backup_enabled),
        backup_day_of_month=int(cfg.backup_day_of_month or 1),
        backup_recipient_email=cfg.backup_recipient_email or "",
        backup_retention_count=int(cfg.backup_retention_count or 6),
        backup_last_run_at=cfg.backup_last_run_at,
        smtp_configured=get_settings().smtp_configured,
    )


@router.patch(
    "/settings",
    response_model=BackupSettingsOut,
    dependencies=[Depends(require_csrf)],
)
def update_backup_settings(
    payload: BackupSettingsPatchIn,
    request: Request,
    principal: AdminPrincipal = Depends(_require_super_admin),
    db: Session = Depends(get_db),
) -> BackupSettingsOut:
    cfg = get_store_settings(db)
    cfg.backup_enabled = payload.backup_enabled
    cfg.backup_day_of_month = payload.backup_day_of_month
    cfg.backup_recipient_email = payload.backup_recipient_email
    cfg.backup_retention_count = payload.backup_retention_count
    cfg.updated_at = utcnow()
    write_audit_log(
        db,
        action="backup.settings_update",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={
            "backup_enabled": payload.backup_enabled,
            "backup_day_of_month": payload.backup_day_of_month,
            "backup_retention_count": payload.backup_retention_count,
            "has_recipient_email": bool(payload.backup_recipient_email),
        },
        request=request,
    )
    db.commit()
    return get_backup_settings(principal, db)


@router.post(
    "/run",
    response_model=BackupRunOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def trigger_manual_backup(
    payload: BackupRunIn,
    request: Request,
    principal: AdminPrincipal = Depends(_require_super_admin),
    db: Session = Depends(get_db),
) -> BackupRunOut:
    rate_limiter.check("admin_backup_run", str(principal.user.id), max_requests=5, window_seconds=900)
    run = create_database_backup(
        db,
        trigger_type="manual",
        created_by_user_id=principal.user.id,
        send_email=payload.send_email,
        recipient_override=payload.recipient_email or None,
    )
    write_audit_log(
        db,
        action="backup.manual_run",
        resource_type="backup_run",
        resource_id=str(run.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={
            "status": run.status,
            "engine": run.engine,
            "file_size_bytes": run.file_size_bytes,
            "email_sent": run.email_sent,
        },
        request=request,
    )
    db.commit()
    return BackupRunOut.model_validate(run)


@router.get("/{backup_id}/download")
def download_backup(
    backup_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(_require_super_admin),
    db: Session = Depends(get_db),
) -> FileResponse:
    run = db.execute(select(BackupRun).where(BackupRun.id == backup_id)).scalar_one_or_none()
    if not run or run.status != "completed":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup archive not found.")
    try:
        file_path = safe_backup_path(run.filename)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid backup filename.")
    if not file_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup file is missing on disk.")

    write_audit_log(
        db,
        action="backup.download",
        resource_type="backup_run",
        resource_id=str(run.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"filename": run.filename},
        request=request,
    )
    db.commit()
    return FileResponse(
        path=file_path,
        filename=run.filename,
        media_type="application/gzip",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{backup_id}", dependencies=[Depends(require_csrf)])
def delete_backup(
    backup_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(_require_super_admin),
    db: Session = Depends(get_db),
) -> dict:
    run = db.execute(select(BackupRun).where(BackupRun.id == backup_id)).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup archive not found.")
    filename = run.filename
    try:
        safe_backup_path(filename).unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass
    db.delete(run)
    write_audit_log(
        db,
        action="backup.delete",
        resource_type="backup_run",
        resource_id=str(backup_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"filename": filename},
        request=request,
    )
    db.commit()
    return {"deleted": True, "id": str(backup_id)}

"""Admin store settings, contact inbox, and security audit log viewer."""

from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.cache import public_cache
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.models.operations import AuditLog, ContactMessage
from app.schemas.admin import AuditLogOut, PublicStoreInfoOut, StoreSettingsUpdateIn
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

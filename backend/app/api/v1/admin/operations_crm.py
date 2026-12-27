"""Admin notifications feed, CRM 10-25 day follow-ups, and festival coupon endpoints."""

import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.models.operations import AdminNotification, CrmFollowup
from app.models.order import Coupon
from app.schemas.admin import (
    AdminNotificationOut,
    CouponIn,
    CouponOut,
    CouponUpdateIn,
    CrmFollowupOut,
    CrmFollowupUpdateIn,
    PublicStoreInfoOut,
    StoreSettingsUpdateIn,
)
from app.services.notification_service import ensure_utc, evaluate_due_crm_followups
from app.services.order_service import get_store_settings
from app.services.report_service import serialize_store_info

router = APIRouter(prefix="/admin", tags=["admin-crm-notifications-coupons"])


def _to_coupon_out(c: Coupon) -> CouponOut:
    slots_remaining: Optional[int] = None
    if c.max_redemptions is not None:
        slots_remaining = max(0, c.max_redemptions - c.redemptions_count)
    return CouponOut(
        id=c.id,
        code=c.code,
        description=c.description,
        discount_mode=c.discount_mode,
        discount_percent=Decimal(c.discount_percent),
        lucky_min_percent=Decimal(c.lucky_min_percent),
        lucky_max_percent=Decimal(c.lucky_max_percent),
        min_order_inr=Decimal(c.min_order_inr),
        max_redemptions=c.max_redemptions,
        redemptions_count=c.redemptions_count,
        slots_remaining=slots_remaining,
        single_use_per_user=c.single_use_per_user,
        is_promoted=c.is_promoted,
        is_active=c.is_active,
        valid_from=c.valid_from,
        valid_until=c.valid_until,
        created_at=c.created_at,
    )


def _to_notif_out(n: AdminNotification) -> AdminNotificationOut:
    return AdminNotificationOut(
        id=n.id,
        order_id=n.order_id,
        notification_type=n.notification_type,
        title=n.title,
        message=n.message,
        customer_name=n.customer_name,
        customer_mobile=n.customer_mobile,
        soap_count=n.soap_count,
        items_summary=n.items_summary,
        is_read=n.is_read,
        created_at=n.created_at,
        read_at=n.read_at,
    )


@router.get("/notifications", response_model=List[AdminNotificationOut])
def admin_list_notifications(
    limit: int = Query(default=60, ge=1, le=200),
    _principal: AdminPrincipal = Depends(require_permission("notifications.read")),
    db: Session = Depends(get_db),
) -> List[AdminNotificationOut]:
    """Return latest order & CRM notifications after evaluating due 10-25 day reminders."""
    store_settings = get_store_settings(db)
    if evaluate_due_crm_followups(db, store_settings):
        db.commit()

    rows = db.execute(
        select(AdminNotification).order_by(AdminNotification.created_at.desc()).limit(limit)
    ).scalars().all()
    return [_to_notif_out(n) for n in rows]


@router.post("/notifications/{notif_id}/read", dependencies=[Depends(require_csrf)])
def admin_mark_notification_read(
    notif_id: uuid.UUID,
    _principal: AdminPrincipal = Depends(require_permission("notifications.read")),
    db: Session = Depends(get_db),
) -> dict:
    row = db.execute(
        select(AdminNotification).where(AdminNotification.id == notif_id)
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if not row.is_read:
        row.is_read = True
        row.read_at = utcnow()
        db.commit()
    return {"message": "Marked as read."}


@router.post("/notifications/read-all", dependencies=[Depends(require_csrf)])
def admin_mark_all_notifications_read(
    _principal: AdminPrincipal = Depends(require_permission("notifications.read")),
    db: Session = Depends(get_db),
) -> dict:
    now = utcnow()
    for row in db.execute(
        select(AdminNotification).where(AdminNotification.is_read.is_(False))
    ).scalars():
        row.is_read = True
        row.read_at = now
    db.commit()
    return {"message": "All notifications marked as read."}


@router.get("/crm/followups", response_model=List[CrmFollowupOut])
def admin_list_crm_followups(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    _principal: AdminPrincipal = Depends(require_permission("crm.manage")),
    db: Session = Depends(get_db),
) -> List[CrmFollowupOut]:
    """List 10-to-25 day CRM customer follow-up records with mobile numbers and soap summaries."""
    store_settings = get_store_settings(db)
    if evaluate_due_crm_followups(db, store_settings):
        db.commit()

    stmt = select(CrmFollowup).order_by(CrmFollowup.reminder_1_due_at.asc())
    if status_filter:
        stmt = stmt.where(CrmFollowup.status == status_filter)
    rows = db.execute(stmt).scalars().all()
    now = utcnow()
    return [
        CrmFollowupOut(
            id=r.id,
            order_id=r.order_id,
            user_id=r.user_id,
            customer_name=r.customer_name,
            customer_mobile=r.customer_mobile,
            soaps_summary=r.soaps_summary,
            total_soaps=r.total_soaps,
            reminder_1_due_at=r.reminder_1_due_at,
            reminder_2_due_at=r.reminder_2_due_at,
            reminder_1_notified_at=r.reminder_1_notified_at,
            reminder_2_notified_at=r.reminder_2_notified_at,
            status=r.status,
            admin_notes=r.admin_notes,
            last_contacted_at=r.last_contacted_at,
            created_at=r.created_at,
            is_due_now=(
                r.status in ("pending", "contacted")
                and (now >= ensure_utc(r.reminder_1_due_at) or now >= ensure_utc(r.reminder_2_due_at))
            ),
        )
        for r in rows
    ]


@router.patch("/crm/followups/{followup_id}", response_model=CrmFollowupOut, dependencies=[Depends(require_csrf)])
def admin_update_crm_followup(
    followup_id: uuid.UUID,
    payload: CrmFollowupUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("crm.manage")),
    db: Session = Depends(get_db),
) -> CrmFollowupOut:
    row = db.execute(select(CrmFollowup).where(CrmFollowup.id == followup_id)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CRM follow-up not found.")

    now = utcnow()
    row.status = payload.status
    if payload.admin_notes is not None:
        row.admin_notes = payload.admin_notes
    if payload.status in ("contacted", "completed"):
        row.last_contacted_at = now
    row.updated_at = now

    write_audit_log(
        db,
        action="crm.followup_updated",
        resource_type="crm_followup",
        resource_id=str(row.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"status": row.status},
        request=request,
    )
    db.commit()
    db.refresh(row)

    return CrmFollowupOut(
        id=row.id,
        order_id=row.order_id,
        user_id=row.user_id,
        customer_name=row.customer_name,
        customer_mobile=row.customer_mobile,
        soaps_summary=row.soaps_summary,
        total_soaps=row.total_soaps,
        reminder_1_due_at=row.reminder_1_due_at,
        reminder_2_due_at=row.reminder_2_due_at,
        reminder_1_notified_at=row.reminder_1_notified_at,
        reminder_2_notified_at=row.reminder_2_notified_at,
        status=row.status,
        admin_notes=row.admin_notes,
        last_contacted_at=row.last_contacted_at,
        created_at=row.created_at,
        is_due_now=(
            row.status in ("pending", "contacted")
            and (now >= ensure_utc(row.reminder_1_due_at) or now >= ensure_utc(row.reminder_2_due_at))
        ),
    )


@router.get("/coupons", response_model=List[CouponOut])
def admin_list_coupons(
    _principal: AdminPrincipal = Depends(require_permission("coupons.manage")),
    db: Session = Depends(get_db),
) -> List[CouponOut]:
    rows = db.execute(select(Coupon).order_by(Coupon.created_at.desc())).scalars().all()
    return [_to_coupon_out(c) for c in rows]


@router.post(
    "/coupons",
    response_model=CouponOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def admin_create_coupon(
    payload: CouponIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("coupons.manage")),
    db: Session = Depends(get_db),
) -> CouponOut:
    """Create a limited-member, single-use festival or lucky 10-15% discount coupon."""
    if payload.discount_mode == "lucky_range":
        if payload.lucky_max_percent < payload.lucky_min_percent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Lucky max discount percentage cannot be less than min percentage.",
            )
        lucky_min_val = payload.lucky_min_percent.quantize(Decimal("0.01"))
        lucky_max_val = payload.lucky_max_percent.quantize(Decimal("0.01"))
    else:
        fixed_val = payload.discount_percent.quantize(Decimal("0.01"))
        lucky_min_val = fixed_val
        lucky_max_val = fixed_val
    exists = db.execute(select(Coupon.id).where(Coupon.code == payload.code)).first()
    if exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Coupon code '{payload.code}' already exists.",
        )

    coupon = Coupon(
        code=payload.code,
        description=payload.description,
        discount_mode=payload.discount_mode,
        discount_percent=payload.discount_percent.quantize(Decimal("0.01")),
        lucky_min_percent=lucky_min_val,
        lucky_max_percent=lucky_max_val,
        min_order_inr=payload.min_order_inr.quantize(Decimal("0.01")),
        max_redemptions=payload.max_redemptions,
        single_use_per_user=payload.single_use_per_user,
        is_promoted=payload.is_promoted,
        is_active=payload.is_active,
        valid_until=payload.valid_until,
    )
    db.add(coupon)
    db.flush()
    write_audit_log(
        db,
        action="coupon.create",
        resource_type="coupon",
        resource_id=str(coupon.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"code": coupon.code, "max_redemptions": coupon.max_redemptions},
        request=request,
    )
    db.commit()
    db.refresh(coupon)
    return _to_coupon_out(coupon)


@router.patch("/coupons/{coupon_id}", response_model=CouponOut, dependencies=[Depends(require_csrf)])
def admin_update_coupon(
    coupon_id: uuid.UUID,
    payload: CouponUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("coupons.manage")),
    db: Session = Depends(get_db),
) -> CouponOut:
    coupon = db.execute(select(Coupon).where(Coupon.id == coupon_id)).scalar_one_or_none()
    if not coupon:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(coupon, k, v)
    write_audit_log(
        db,
        action="coupon.update",
        resource_type="coupon",
        resource_id=str(coupon.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"code": coupon.code},
        request=request,
    )
    db.commit()
    db.refresh(coupon)
    return _to_coupon_out(coupon)


@router.delete("/coupons/{coupon_id}", dependencies=[Depends(require_csrf)])
def admin_delete_coupon(
    coupon_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("coupons.manage")),
    db: Session = Depends(get_db),
) -> dict:
    coupon = db.execute(select(Coupon).where(Coupon.id == coupon_id)).scalar_one_or_none()
    if not coupon:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found.")
    code = coupon.code
    db.delete(coupon)
    write_audit_log(
        db,
        action="coupon.delete",
        resource_type="coupon",
        resource_id=str(coupon_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"code": code},
        request=request,
    )
    db.commit()
    return {"message": f"Coupon {code} deleted."}


@router.patch("/promo-banner", response_model=PublicStoreInfoOut, dependencies=[Depends(require_csrf)])
def admin_update_top_promo_banner(
    payload: StoreSettingsUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("coupons.manage")),
    db: Session = Depends(get_db),
) -> PublicStoreInfoOut:
    """Allow Super Admin / Store Admin to update live top announcement offer %, text, code & timer."""
    allowed_fields = {
        "promo_banner_enabled",
        "promo_banner_text",
        "promo_offer_percent",
        "promo_offer_code",
        "promo_starts_at",
        "promo_ends_at",
    }
    row = get_store_settings(db)
    raw_updates = payload.model_dump(exclude_unset=True)
    updates = {k: v for k, v in raw_updates.items() if k in allowed_fields}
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
        action="settings.promo_banner_updated",
        resource_type="store_settings",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"updated_fields": sorted(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(row)
    return serialize_store_info(
        row,
        payment_gateway_enabled=get_settings().payment_gateway_enabled,
        include_admin_secrets=False,
    )

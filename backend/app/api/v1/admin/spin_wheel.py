"""Admin Lucky Draw Spin Wheel management API (4-15 slices, on/off switch, winner log)."""

from __future__ import annotations

from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.cache import public_cache
from app.core.database import get_db, utcnow
from app.models.spin_wheel import SpinWheelConfig, SpinWheelEntry, SpinWheelSlice
from app.schemas.spin_wheel import (
    SpinWheelAdminOut,
    SpinWheelConfigUpdateIn,
    SpinWheelEntryAdminOut,
    SpinWheelSliceOut,
)

router = APIRouter(prefix="/admin/spin-wheel", tags=["admin-spin-wheel"])

CACHE_KEY_SPIN_WHEEL = "public:spin_wheel"

DEFAULT_SLICES = [
    ("5% Off", "percent_off", Decimal("5.00"), None, "#9C2220", 30),
    ("Better Luck", "better_luck", Decimal("0.00"), None, "#6B7280", 35),
    ("10% Off", "percent_off", Decimal("10.00"), None, "#B45309", 18),
    ("Free Mini Soap", "free_item", Decimal("0.00"), "Free small soap with next order", "#9C2220", 7),
    ("15% Off", "percent_off", Decimal("15.00"), None, "#991B1B", 10),
]


def get_or_init_spin_wheel(db: Session) -> tuple[SpinWheelConfig, List[SpinWheelSlice]]:
    cfg = db.get(SpinWheelConfig, 1)
    if not cfg:
        cfg = SpinWheelConfig(
            id=1,
            is_enabled=False,
            title="Spin & Win",
            subtitle="Try your luck for exclusive rewards saved directly to your account!",
            max_spins_per_customer=3,
        )
        db.add(cfg)
        db.flush()

    slices = (
        db.execute(select(SpinWheelSlice).order_by(SpinWheelSlice.display_order.asc()))
        .scalars()
        .all()
    )
    if not slices:
        for idx, (label, ptype, pct, note, color, weight) in enumerate(DEFAULT_SLICES):
            db.add(
                SpinWheelSlice(
                    label=label,
                    prize_type=ptype,
                    discount_percent=pct,
                    reward_note=note,
                    color_hex=color,
                    weight=weight,
                    display_order=idx,
                )
            )
        db.commit()
        db.refresh(cfg)
        slices = (
            db.execute(select(SpinWheelSlice).order_by(SpinWheelSlice.display_order.asc()))
            .scalars()
            .all()
        )
    return cfg, slices


@router.get("", response_model=SpinWheelAdminOut)
def admin_get_spin_wheel(
    _principal: AdminPrincipal = Depends(require_permission("coupons.manage")),
    db: Session = Depends(get_db),
) -> SpinWheelAdminOut:
    cfg, slices = get_or_init_spin_wheel(db)
    entries = (
        db.execute(
            select(SpinWheelEntry)
            .options(joinedload(SpinWheelEntry.user))
            .order_by(SpinWheelEntry.created_at.desc())
            .limit(50)
        )
        .unique()
        .scalars()
        .all()
    )
    return SpinWheelAdminOut(
        is_enabled=cfg.is_enabled,
        title=cfg.title,
        subtitle=cfg.subtitle,
        max_spins_per_customer=cfg.max_spins_per_customer,
        slices=[SpinWheelSliceOut.model_validate(s) for s in slices],
        recent_entries=[
            SpinWheelEntryAdminOut(
                id=e.id,
                customer_email=e.user.email if e.user else "customer",
                prize_label=e.prize_label,
                prize_type=e.prize_type,
                discount_percent=Decimal(e.discount_percent or 0),
                reward_note=e.reward_note,
                is_redeemed=e.is_redeemed,
                created_at=e.created_at,
            )
            for e in entries
        ],
    )


@router.put(
    "",
    response_model=SpinWheelAdminOut,
    dependencies=[Depends(require_csrf)],
)
def admin_update_spin_wheel(
    payload: SpinWheelConfigUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("coupons.manage")),
    db: Session = Depends(get_db),
) -> SpinWheelAdminOut:
    cfg, _ = get_or_init_spin_wheel(db)
    cfg.is_enabled = payload.is_enabled
    cfg.title = payload.title
    cfg.subtitle = payload.subtitle
    cfg.max_spins_per_customer = payload.max_spins_per_customer
    cfg.updated_at = utcnow()

    # Replace slice configuration atomically (4 to 15 slices validated by Pydantic)
    db.execute(delete(SpinWheelSlice))
    for idx, sl in enumerate(payload.slices):
        pct = sl.discount_percent if sl.prize_type == "percent_off" else Decimal("0.00")
        db.add(
            SpinWheelSlice(
                label=sl.label,
                prize_type=sl.prize_type,
                discount_percent=pct,
                reward_note=sl.reward_note,
                color_hex=sl.color_hex,
                weight=sl.weight,
                display_order=idx,
            )
        )

    write_audit_log(
        db,
        action="spin_wheel.update",
        resource_type="spin_wheel",
        resource_id="1",
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={
            "is_enabled": payload.is_enabled,
            "max_spins_per_customer": payload.max_spins_per_customer,
            "slice_count": len(payload.slices),
        },
        request=request,
    )
    db.commit()
    public_cache.delete(CACHE_KEY_SPIN_WHEEL)
    return admin_get_spin_wheel(principal, db)

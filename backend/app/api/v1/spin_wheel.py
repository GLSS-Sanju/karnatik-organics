"""Public & customer Lucky Draw Spin Wheel endpoints (server-side anti-cheat draw)."""

from __future__ import annotations

import random

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_customer, require_csrf
from app.api.v1.admin.spin_wheel import CACHE_KEY_SPIN_WHEEL, get_or_init_spin_wheel
from app.core.cache import public_cache
from app.core.database import get_db
from app.core.rate_limit import get_client_ip, rate_limiter
from app.models.spin_wheel import SpinWheelEntry, SpinWheelSlice
from app.models.user import User
from app.schemas.spin_wheel import (
    PublicSpinWheelOut,
    PublicSpinWheelSliceOut,
    SpinDrawResultOut,
    SpinWheelEntryOut,
    SpinWheelStatusOut,
)

router = APIRouter(tags=["spin-wheel"])

_SYS_RNG = random.SystemRandom()


@router.get("/public/spin-wheel", response_model=PublicSpinWheelOut)
def get_public_spin_wheel(response: Response, db: Session = Depends(get_db)) -> PublicSpinWheelOut:
    """Return active spin wheel slices without exposing internal weights or coupon codes."""
    response.headers["Cache-Control"] = "public, max-age=60"
    cached = public_cache.get_json(CACHE_KEY_SPIN_WHEEL)
    if cached is not None:
        return PublicSpinWheelOut.model_validate(cached)
    cfg, slices = get_or_init_spin_wheel(db)
    if not cfg.is_enabled or len(slices) < 4:
        out = PublicSpinWheelOut(enabled=False, slices=[])
        public_cache.set_json(CACHE_KEY_SPIN_WHEEL, out.model_dump(mode="json"))
        return out
    out = PublicSpinWheelOut(
        enabled=True,
        title=cfg.title,
        subtitle=cfg.subtitle,
        max_spins_per_customer=cfg.max_spins_per_customer,
        slices=[
            PublicSpinWheelSliceOut(
                id=s.id,
                label=s.label,
                prize_type=s.prize_type,
                color_hex=s.color_hex,
                display_order=s.display_order,
            )
            for s in slices
        ],
    )
    public_cache.set_json(CACHE_KEY_SPIN_WHEEL, out.model_dump(mode="json"))
    return out


@router.get("/spin-wheel/me", response_model=SpinWheelStatusOut)
def get_my_spin_status(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> SpinWheelStatusOut:
    cfg, slices = get_or_init_spin_wheel(db)
    entries = (
        db.execute(
            select(SpinWheelEntry)
            .where(SpinWheelEntry.user_id == customer.id)
            .order_by(SpinWheelEntry.created_at.desc())
        )
        .scalars()
        .all()
    )
    used = len(entries)
    remaining = max(0, cfg.max_spins_per_customer - used)
    return SpinWheelStatusOut(
        enabled=bool(cfg.is_enabled and len(slices) >= 4),
        spins_used=used,
        spins_remaining=remaining,
        max_spins_per_customer=cfg.max_spins_per_customer,
        prizes=[SpinWheelEntryOut.model_validate(e) for e in entries],
    )


@router.post(
    "/spin-wheel/spin",
    response_model=SpinDrawResultOut,
    dependencies=[Depends(require_csrf)],
)
def draw_spin_wheel(
    request: Request,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> SpinDrawResultOut:
    """Perform an anti-cheat, server-side weighted spin draw for the signed-in customer."""
    rate_limiter.check("spin_wheel_draw", f"{customer.id}:{get_client_ip(request)}", max_requests=10, window_seconds=60)

    cfg, slices = get_or_init_spin_wheel(db)
    if not cfg.is_enabled or len(slices) < 4:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Spin Wheel is currently turned off.",
        )

    used = (
        db.execute(
            select(func.count(SpinWheelEntry.id)).where(SpinWheelEntry.user_id == customer.id)
        ).scalar()
        or 0
    )
    if used >= cfg.max_spins_per_customer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You have already used all {cfg.max_spins_per_customer} spins.",
        )

    weights = [max(1, int(s.weight)) for s in slices]
    winning_index = _SYS_RNG.choices(range(len(slices)), weights=weights, k=1)[0]
    winner: SpinWheelSlice = slices[winning_index]

    entry = SpinWheelEntry(
        user_id=customer.id,
        slice_id=winner.id,
        prize_label=winner.label,
        prize_type=winner.prize_type,
        discount_percent=winner.discount_percent,
        reward_note=winner.reward_note,
        is_redeemed=False,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    next_used = used + 1
    return SpinDrawResultOut(
        winning_index=winning_index,
        winning_slice_id=winner.id,
        entry=SpinWheelEntryOut.model_validate(entry),
        spins_used=next_used,
        spins_remaining=max(0, cfg.max_spins_per_customer - next_used),
    )

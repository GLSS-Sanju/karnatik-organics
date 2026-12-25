"""Coupon code validation, single-use member locks, and lucky 10-15% discount calculation."""

import hashlib
import hmac
import uuid
from decimal import Decimal
from typing import Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.models.order import Coupon, CouponRedemption
from app.services.notification_service import ensure_utc


def compute_lucky_percent(coupon: Coupon, user_id: uuid.UUID) -> Decimal:
    """Compute a fair, consistent lucky % within [lucky_min, lucky_max] per (coupon, user)."""
    lo = int(Decimal(coupon.lucky_min_percent or 10))
    hi = int(Decimal(coupon.lucky_max_percent or 15))
    if hi <= lo:
        return Decimal(lo).quantize(Decimal("0.01"))
    secret = get_settings().secret_key.encode("utf-8")
    digest = hmac.new(secret, f"{coupon.id}:{user_id}".encode("utf-8"), hashlib.sha512).digest()
    pick = lo + (int.from_bytes(digest[:4], "big") % (hi - lo + 1))
    return Decimal(pick).quantize(Decimal("0.01"))


def validate_coupon_for_user(
    db: Session,
    raw_code: str,
    user_id: uuid.UUID,
    subtotal: Decimal,
    *,
    lock_for_update: bool = False,
) -> Tuple[Coupon, Decimal, Decimal, Optional[int]]:
    """Validate coupon eligibility, single-use, and member caps, returning discount details."""
    code = (raw_code or "").strip().upper()
    stmt = select(Coupon).where(Coupon.code == code)
    if lock_for_update:
        stmt = stmt.with_for_update()
    coupon = db.execute(stmt).scalar_one_or_none()

    if not coupon or not coupon.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Coupon code is invalid or inactive.",
        )

    now = utcnow()
    if ensure_utc(coupon.valid_from) > now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This festival offer is not active yet.",
        )
    if coupon.valid_until and ensure_utc(coupon.valid_until) < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This coupon code has expired.",
        )

    if subtotal < Decimal(coupon.min_order_inr or 0):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Minimum order of INR {Decimal(coupon.min_order_inr):.2f} required for {coupon.code}.",
        )

    if coupon.max_redemptions is not None and coupon.redemptions_count >= coupon.max_redemptions:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Coupon {coupon.code} has reached its {coupon.max_redemptions}-member redemption limit.",
        )

    if coupon.single_use_per_user:
        already_used = db.execute(
            select(CouponRedemption.id).where(
                CouponRedemption.coupon_id == coupon.id,
                CouponRedemption.user_id == user_id,
            )
        ).first()
        if already_used:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"You have already used single-use coupon {coupon.code}.",
            )

    if coupon.discount_mode == "lucky_range":
        applied_pct = compute_lucky_percent(coupon, user_id)
    else:
        applied_pct = Decimal(coupon.discount_percent).quantize(Decimal("0.01"))

    discount_inr = (subtotal * applied_pct / Decimal("100")).quantize(Decimal("0.01"))
    if discount_inr > subtotal:
        discount_inr = subtotal

    slots_remaining: Optional[int] = None
    if coupon.max_redemptions is not None:
        slots_remaining = max(0, coupon.max_redemptions - coupon.redemptions_count)

    return coupon, applied_pct, discount_inr, slots_remaining

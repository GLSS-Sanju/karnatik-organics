"""Admin customer management endpoints (strictly excludes password hashes and tokens)."""

import uuid
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.database import get_db, utcnow
from app.models.order import Order, OrderItem
from app.models.user import CustomerProfile, User, UserSession
from app.schemas.admin import (
    AdminCustomerDetailOut,
    AdminCustomerSummaryOut,
    CustomerStatusUpdateIn,
)
from app.services.report_service import order_to_summary

router = APIRouter(prefix="/admin/customers", tags=["admin-customers"])


@router.get("", response_model=List[AdminCustomerSummaryOut])
def list_customers(
    search: Optional[str] = Query(default=None, max_length=120),
    is_active: Optional[bool] = Query(default=None),
    _principal: AdminPrincipal = Depends(require_permission("customers.read")),
    db: Session = Depends(get_db),
) -> List[AdminCustomerSummaryOut]:
    """List customer accounts without ever exposing password hashes or tokens."""
    stmt = (
        select(User)
        .options(joinedload(User.customer_profile))
        .where(User.user_type == "customer")
        .order_by(User.created_at.desc())
    )
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))

    users = db.execute(stmt).unique().scalars().all()
    if search and search.strip():
        term_lower = search.strip().lower()
        users = [
            u
            for u in users
            if term_lower in u.email.lower()
            or (
                u.customer_profile is not None
                and (
                    term_lower in u.customer_profile.full_name.lower()
                    or term_lower in u.customer_profile.mobile_number.lower()
                )
            )
        ]
    if not users:
        return []

    user_ids = [u.id for u in users]
    agg: Dict[uuid.UUID, Tuple[int, Decimal]] = {}
    for uid, cnt, total in db.execute(
        select(
            Order.user_id,
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_inr), 0),
        )
        .where(Order.user_id.in_(user_ids))
        .group_by(Order.user_id)
    ):
        agg[uid] = (int(cnt), Decimal(total).quantize(Decimal("0.01")))

    result: List[AdminCustomerSummaryOut] = []
    for u in users:
        prof = u.customer_profile
        order_cnt, total_spent = agg.get(u.id, (0, Decimal("0.00")))
        result.append(
            AdminCustomerSummaryOut(
                id=u.id,
                full_name=prof.full_name if prof else "",
                email=u.email,
                mobile_number=prof.mobile_number if prof else "",
                is_active=u.is_active,
                created_at=u.created_at,
                total_orders=order_cnt,
                total_spent_inr=total_spent,
            )
        )
    return result


@router.get("/{customer_id}", response_model=AdminCustomerDetailOut)
def get_customer_detail(
    customer_id: uuid.UUID,
    _principal: AdminPrincipal = Depends(require_permission("customers.read")),
    db: Session = Depends(get_db),
) -> AdminCustomerDetailOut:
    """View customer profile and order history (strictly sanitized)."""
    user = (
        db.execute(
            select(User)
            .options(joinedload(User.customer_profile))
            .where(User.id == customer_id, User.user_type == "customer")
        )
        .unique()
        .scalar_one_or_none()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    orders = db.execute(
        select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc())
    ).scalars().all()
    counts: Dict[uuid.UUID, int] = {}
    if orders:
        for oid, qty in db.execute(
            select(OrderItem.order_id, func.coalesce(func.sum(OrderItem.quantity), 0))
            .where(OrderItem.order_id.in_([o.id for o in orders]))
            .group_by(OrderItem.order_id)
        ):
            counts[oid] = int(qty)

    total_spent = sum((Decimal(o.total_inr) for o in orders), Decimal("0.00")).quantize(
        Decimal("0.01")
    )
    prof = user.customer_profile
    return AdminCustomerDetailOut(
        id=user.id,
        full_name=prof.full_name if prof else "",
        email=user.email,
        mobile_number=prof.mobile_number if prof else "",
        is_active=user.is_active,
        created_at=user.created_at,
        total_orders=len(orders),
        total_spent_inr=total_spent,
        orders=[order_to_summary(o, counts.get(o.id, 0)) for o in orders],
    )


@router.patch(
    "/{customer_id}/status",
    response_model=AdminCustomerSummaryOut,
    dependencies=[Depends(require_csrf)],
)
def update_customer_status(
    customer_id: uuid.UUID,
    payload: CustomerStatusUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("customers.manage")),
    db: Session = Depends(get_db),
) -> AdminCustomerSummaryOut:
    """Activate or suspend a customer account, revoking sessions on suspension."""
    user = (
        db.execute(
            select(User)
            .options(joinedload(User.customer_profile))
            .where(User.id == customer_id, User.user_type == "customer")
        )
        .unique()
        .scalar_one_or_none()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    prev_status = user.is_active
    now = utcnow()
    user.is_active = payload.is_active
    user.updated_at = now

    if not payload.is_active:
        for sess in db.execute(
            select(UserSession).where(
                UserSession.user_id == user.id,
                UserSession.revoked_at.is_(None),
            )
        ).scalars():
            sess.revoked_at = now

    write_audit_log(
        db,
        action="customer.status_updated",
        resource_type="customer",
        resource_id=str(user.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"previous": prev_status, "new": payload.is_active, "reason": payload.reason},
        request=request,
    )
    db.commit()

    order_stats = db.execute(
        select(func.count(Order.id), func.coalesce(func.sum(Order.total_inr), 0)).where(
            Order.user_id == user.id
        )
    ).one()

    prof = user.customer_profile
    return AdminCustomerSummaryOut(
        id=user.id,
        full_name=prof.full_name if prof else "",
        email=user.email,
        mobile_number=prof.mobile_number if prof else "",
        is_active=user.is_active,
        created_at=user.created_at,
        total_orders=int(order_stats[0] or 0),
        total_spent_inr=Decimal(order_stats[1] or 0).quantize(Decimal("0.01")),
    )

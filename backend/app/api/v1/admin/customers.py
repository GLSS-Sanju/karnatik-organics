"""Admin customer management endpoints (strictly excludes password hashes and tokens)."""

import math
import uuid
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.database import get_db, utcnow
from app.core.security import hash_lookup_key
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
    response: Response,
    search: Optional[str] = Query(default=None, max_length=120),
    is_active: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    _principal: AdminPrincipal = Depends(require_permission("customers.read")),
    db: Session = Depends(get_db),
) -> List[AdminCustomerSummaryOut]:
    """List customer accounts with SQL pagination & indexed blind-index lookup (no full-table PII scans)."""
    filters = [User.user_type == "customer"]
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))

    join_profile = False
    if search and search.strip():
        raw = search.strip()
        if "@" in raw:
            filters.append(User.email_hash == hash_lookup_key(raw.lower(), purpose="email"))
        else:
            digits = "".join(ch for ch in raw if ch.isdigit())
            parsed_uuid: Optional[uuid.UUID] = None
            try:
                parsed_uuid = uuid.UUID(raw)
            except ValueError:
                pass
            if parsed_uuid is not None:
                filters.append(User.id == parsed_uuid)
            elif len(digits) >= 7:
                join_profile = True
                filters.append(
                    CustomerProfile.mobile_hash == hash_lookup_key(raw, purpose="mobile")
                )
            else:
                # Encrypted PII names cannot be indexed with LIKE at 100k scale; return empty for exact-only miss
                response.headers["X-Total-Count"] = "0"
                response.headers["X-Page"] = str(page)
                response.headers["X-Page-Size"] = str(page_size)
                response.headers["X-Total-Pages"] = "1"
                return []

    count_stmt = select(func.count(User.id)).select_from(User)
    stmt = (
        select(User)
        .options(joinedload(User.customer_profile))
        .order_by(User.created_at.desc(), User.id.asc())
    )
    if join_profile:
        count_stmt = count_stmt.join(CustomerProfile, CustomerProfile.user_id == User.id)
        stmt = stmt.join(CustomerProfile, CustomerProfile.user_id == User.id)

    total_count = int(db.execute(count_stmt.where(*filters)).scalar() or 0)
    total_pages = max(1, math.ceil(total_count / page_size)) if total_count > 0 else 1
    offset = (page - 1) * page_size
    users = db.execute(stmt.where(*filters).offset(offset).limit(page_size)).unique().scalars().all()

    response.headers["X-Total-Count"] = str(total_count)
    response.headers["X-Page"] = str(page)
    response.headers["X-Page-Size"] = str(page_size)
    response.headers["X-Total-Pages"] = str(total_pages)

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

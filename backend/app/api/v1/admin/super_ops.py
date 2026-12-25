"""Super-Admin-only endpoints: Soap Capital Investments, P&L Summary & Store Data Reset/Wipe."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.database import get_db, utcnow
from app.core.security import verify_password, verify_totp_code
from app.models.operations import (
    AdminNotification,
    AuditLog,
    ContactMessage,
    CrmFollowup,
    CustomerNotification,
    InvestmentRecord,
    NewsletterSubscriber,
)
from app.models.order import (
    Address,
    Cart,
    CartItem,
    Coupon,
    CouponRedemption,
    CustomerPaymentPreference,
    InventoryReservation,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
)
from app.models.product import (
    Category,
    Inventory,
    InventoryTransaction,
    Product,
    ProductImage,
    Review,
    WishlistItem,
)
from app.models.user import CustomerProfile, PasswordResetToken, User, UserSession
from app.schemas.admin import (
    DataResetIn,
    DataResetOut,
    InvestmentIn,
    InvestmentOut,
    InvestmentSummaryOut,
)
from app.services.report_service import build_dashboard_stats

router = APIRouter(prefix="/admin", tags=["admin-super-ops"])


@router.get("/investments", response_model=InvestmentSummaryOut)
def list_investments_and_summary(
    _principal: AdminPrincipal = Depends(require_permission("investments.manage")),
    db: Session = Depends(get_db),
) -> InvestmentSummaryOut:
    """Super-Admin-only financial view: Rupees invested for soaps vs total sales & net profit/loss."""
    stats = build_dashboard_stats(db)
    rows = db.execute(
        select(InvestmentRecord).order_by(InvestmentRecord.invested_at.desc(), InvestmentRecord.created_at.desc())
    ).scalars().all()
    return InvestmentSummaryOut(
        total_invested_inr=stats.total_invested_inr,
        total_sales_inr=stats.total_revenue_inr,
        gross_sales_inr=stats.gross_sales_inr,
        cogs_sold_inr=stats.total_cost_inr,
        inventory_cost_value_inr=stats.inventory_cost_value_inr,
        net_profit_inr=stats.net_profit_inr,
        net_loss_inr=stats.net_loss_inr,
        investment_net_balance_inr=stats.investment_net_balance_inr,
        entries=[
            InvestmentOut(
                id=r.id,
                title=r.title,
                category=r.category,
                amount_inr=Decimal(r.amount_inr),
                notes=r.notes,
                invested_at=r.invested_at,
                created_at=r.created_at,
            )
            for r in rows
        ],
    )


@router.post(
    "/investments",
    response_model=InvestmentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def record_investment(
    payload: InvestmentIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("investments.manage")),
    db: Session = Depends(get_db),
) -> InvestmentOut:
    """Record soap manufacturing / capital investment rupees (Super Admin only)."""
    now = utcnow()
    rec = InvestmentRecord(
        title=payload.title,
        category=payload.category,
        amount_inr=payload.amount_inr.quantize(Decimal("0.01")),
        notes=payload.notes,
        invested_at=payload.invested_at or now,
        recorded_by_user_id=principal.user.id,
        created_at=now,
    )
    db.add(rec)
    db.flush()

    write_audit_log(
        db,
        action="admin.investment_created",
        resource_type="investment_record",
        resource_id=str(rec.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"amount_inr": str(rec.amount_inr), "category": rec.category},
        request=request,
    )
    db.commit()
    db.refresh(rec)
    return InvestmentOut(
        id=rec.id,
        title=rec.title,
        category=rec.category,
        amount_inr=Decimal(rec.amount_inr),
        notes=rec.notes,
        invested_at=rec.invested_at,
        created_at=rec.created_at,
    )


@router.delete("/investments/{investment_id}", dependencies=[Depends(require_csrf)])
def delete_investment(
    investment_id: uuid.UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("investments.manage")),
    db: Session = Depends(get_db),
) -> dict:
    rec = db.execute(
        select(InvestmentRecord).where(InvestmentRecord.id == investment_id)
    ).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Investment entry not found.")
    db.delete(rec)
    write_audit_log(
        db,
        action="admin.investment_deleted",
        resource_type="investment_record",
        resource_id=str(investment_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        request=request,
    )
    db.commit()
    return {"message": "Investment record deleted."}


def _purge_model(db: Session, model) -> int:
    cnt = int(db.execute(select(func.count()).select_from(model)).scalar() or 0)
    db.execute(delete(model))
    return cnt


@router.post("/data-reset", response_model=DataResetOut, dependencies=[Depends(require_csrf)])
def reset_store_data(
    payload: DataResetIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("data.reset")),
    db: Session = Depends(get_db),
) -> DataResetOut:
    """Super-Admin-only factory reset / remove / delete data tool preserving admin login & RBAC."""
    if not verify_password(payload.current_password, principal.user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current Super Admin password is incorrect.",
        )
    if principal.admin_user.totp_enabled and not verify_totp_code(
        principal.admin_user.totp_secret_encrypted, payload.totp_code
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid TOTP 2FA code is required for data reset.",
        )

    expected_phrase = "DELETE ALL DATA" if payload.scope == "full_factory_wipe" else "RESET DATA"
    if payload.confirm_text.strip().upper() != expected_phrase:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Type '{expected_phrase}' exactly to confirm this operation.",
        )

    counts: dict[str, int] = {}

    # Scope 1: Orders, payments, holds, notifications, CRM follow-ups, contact messages & old audit logs
    counts["coupon_redemptions"] = _purge_model(db, CouponRedemption)
    counts["order_status_history"] = _purge_model(db, OrderStatusHistory)
    counts["payments"] = _purge_model(db, Payment)
    counts["order_items"] = _purge_model(db, OrderItem)
    counts["admin_notifications"] = _purge_model(db, AdminNotification)
    counts["customer_notifications"] = _purge_model(db, CustomerNotification)
    counts["crm_followups"] = _purge_model(db, CrmFollowup)
    counts["inventory_reservations"] = _purge_model(db, InventoryReservation)
    counts["orders"] = _purge_model(db, Order)
    counts["contact_messages"] = _purge_model(db, ContactMessage)

    # Scope 2: Customer accounts, carts, reviews, wishlist & customer sessions
    if payload.scope in ("customers_and_orders", "full_factory_wipe"):
        counts["reviews"] = _purge_model(db, Review)
        counts["wishlist_items"] = _purge_model(db, WishlistItem)
        counts["cart_items"] = _purge_model(db, CartItem)
        counts["carts"] = _purge_model(db, Cart)
        counts["addresses"] = _purge_model(db, Address)
        counts["customer_payment_preferences"] = _purge_model(db, CustomerPaymentPreference)
        counts["newsletter_subscribers"] = _purge_model(db, NewsletterSubscriber)

        cust_ids = list(
            db.execute(select(User.id).where(User.user_type == "customer")).scalars().all()
        )
        if cust_ids:
            counts["customer_sessions"] = int(
                db.execute(
                    select(func.count()).select_from(UserSession).where(UserSession.user_id.in_(cust_ids))
                ).scalar()
                or 0
            )
            db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id.in_(cust_ids)))
            db.execute(delete(UserSession).where(UserSession.user_id.in_(cust_ids)))
            db.execute(delete(CustomerProfile).where(CustomerProfile.user_id.in_(cust_ids)))
            counts["customers"] = len(cust_ids)
            db.execute(delete(User).where(User.id.in_(cust_ids)))
        else:
            counts["customers"] = 0

    # Scope 3: Full Factory Wipe — delete all products, inventory, categories, coupons & investments too
    if payload.scope == "full_factory_wipe":
        counts["coupons"] = _purge_model(db, Coupon)
        counts["investment_records"] = _purge_model(db, InvestmentRecord)
        counts["inventory_transactions"] = _purge_model(db, InventoryTransaction)
        counts["inventory"] = _purge_model(db, Inventory)
        counts["product_images"] = _purge_model(db, ProductImage)
        counts["products"] = _purge_model(db, Product)
        counts["categories"] = _purge_model(db, Category)

    counts["audit_logs"] = _purge_model(db, AuditLog)

    write_audit_log(
        db,
        action="admin.data_reset",
        resource_type="system",
        resource_id=payload.scope,
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"scope": payload.scope, "deleted_counts": counts},
        request=request,
    )
    db.commit()

    return DataResetOut(
        scope=payload.scope,
        deleted_counts=counts,
        message=f"Store reset '{payload.scope}' completed. Active Super Admin login and store settings preserved.",
    )

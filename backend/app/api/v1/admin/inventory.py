"""Admin inventory monitoring, manual stock adjustments, and immutable ledger."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_csrf, require_permission, write_audit_log
from app.core.database import get_db, utcnow
from app.models.product import Inventory, InventoryTransaction, Product
from app.schemas.product import (
    InventoryAdjustIn,
    InventoryItemOut,
    InventoryTransactionOut,
)

router = APIRouter(prefix="/admin/inventory", tags=["admin-inventory"])


@router.get("", response_model=List[InventoryItemOut])
def list_inventory(
    filter_status: Optional[str] = Query(default=None, pattern="^(low_stock|out_of_stock|in_stock)$"),
    _principal: AdminPrincipal = Depends(require_permission("inventory.read")),
    db: Session = Depends(get_db),
) -> List[InventoryItemOut]:
    rows = db.execute(
        select(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .order_by(Inventory.available_quantity.asc(), Product.name.asc())
    ).all()

    items = [
        InventoryItemOut(
            product_id=p.id,
            sku=p.sku,
            product_name=p.name,
            available_quantity=inv.available_quantity,
            low_stock_threshold=inv.low_stock_threshold,
            stock_status=inv.stock_status,
            is_active=p.is_active,
            updated_at=inv.updated_at,
        )
        for p, inv in rows
    ]
    if filter_status:
        items = [i for i in items if i.stock_status == filter_status]
    return items


@router.get("/transactions", response_model=List[InventoryTransactionOut])
def list_inventory_transactions(
    limit: int = Query(default=100, ge=1, le=500),
    _principal: AdminPrincipal = Depends(require_permission("inventory.read")),
    db: Session = Depends(get_db),
) -> List[InventoryTransactionOut]:
    rows = db.execute(
        select(InventoryTransaction, Product.name)
        .join(Product, Product.id == InventoryTransaction.product_id)
        .order_by(InventoryTransaction.created_at.desc())
        .limit(limit)
    ).all()
    return [
        InventoryTransactionOut(
            id=tx.id,
            product_id=tx.product_id,
            product_name=pname,
            quantity_delta=tx.quantity_delta,
            quantity_after=tx.quantity_after,
            reason=tx.reason,
            reference_order_id=tx.reference_order_id,
            note=tx.note,
            created_at=tx.created_at,
        )
        for tx, pname in rows
    ]


@router.post(
    "/{product_id}/adjust",
    response_model=InventoryItemOut,
    dependencies=[Depends(require_csrf)],
)
def adjust_inventory(
    product_id: uuid.UUID,
    payload: InventoryAdjustIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("inventory.adjust")),
    db: Session = Depends(get_db),
) -> InventoryItemOut:
    """Perform an audited atomic stock adjustment using row locking."""
    product = db.execute(select(Product).where(Product.id == product_id)).scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    inv = db.execute(
        select(Inventory).where(Inventory.product_id == product_id).with_for_update()
    ).scalar_one_or_none()
    if not inv:
        inv = Inventory(product_id=product_id, available_quantity=0, low_stock_threshold=5)
        db.add(inv)
        db.flush()

    new_qty = inv.available_quantity + payload.quantity_delta
    if new_qty < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Adjustment would result in negative stock ({new_qty}).",
        )

    inv.available_quantity = new_qty
    if payload.low_stock_threshold is not None:
        inv.low_stock_threshold = payload.low_stock_threshold
    inv.updated_at = utcnow()

    db.add(
        InventoryTransaction(
            product_id=product_id,
            quantity_delta=payload.quantity_delta,
            quantity_after=new_qty,
            reason=payload.reason,
            performed_by_user_id=principal.user.id,
            note=payload.note,
        )
    )
    write_audit_log(
        db,
        action="inventory.adjust",
        resource_type="inventory",
        resource_id=str(product_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={
            "delta": payload.quantity_delta,
            "quantity_after": new_qty,
            "reason": payload.reason,
            "note": payload.note,
        },
        request=request,
    )
    db.commit()
    db.refresh(inv)

    return InventoryItemOut(
        product_id=product.id,
        sku=product.sku,
        product_name=product.name,
        available_quantity=inv.available_quantity,
        low_stock_threshold=inv.low_stock_threshold,
        stock_status=inv.stock_status,
        is_active=product.is_active,
        updated_at=inv.updated_at,
    )

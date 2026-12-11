"""Persistent customer shopping cart endpoints with backend stock & price validation."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_customer, require_csrf
from app.core.database import get_db, utcnow
from app.models.order import CartItem
from app.models.product import Product
from app.models.user import User
from app.schemas.order import CartItemAddIn, CartItemUpdateIn, CartOut, CartSyncIn
from app.services.order_service import build_cart_response, get_or_create_cart

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartOut)
def get_cart(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartOut:
    """Fetch current customer cart recalculated with live prices and shipping rules."""
    return build_cart_response(db, customer.id)


@router.post("/items", response_model=CartOut, dependencies=[Depends(require_csrf)])
def add_to_cart(
    payload: CartItemAddIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartOut:
    """Add quantity of an active product to cart, enforcing live stock limits."""
    product = db.execute(
        select(Product)
        .options(joinedload(Product.inventory))
        .where(Product.id == payload.product_id, Product.is_active.is_(True))
    ).scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    available = product.inventory.available_quantity if product.inventory else 0
    if available <= 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{product.name} is currently out of stock.",
        )

    cart = get_or_create_cart(db, customer.id)
    item = db.execute(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product.id)
    ).scalar_one_or_none()

    new_qty = (item.quantity if item else 0) + payload.quantity
    if new_qty > available:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only {available} units of {product.name} are available.",
        )

    if item:
        item.quantity = new_qty
    else:
        db.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=new_qty))
    cart.updated_at = utcnow()
    db.commit()
    return build_cart_response(db, customer.id)


@router.patch("/items/{product_id}", response_model=CartOut, dependencies=[Depends(require_csrf)])
def update_cart_item(
    product_id: uuid.UUID,
    payload: CartItemUpdateIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartOut:
    """Update line-item quantity (0 removes the item)."""
    cart = get_or_create_cart(db, customer.id)
    item = db.execute(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    if payload.quantity == 0:
        db.delete(item)
    else:
        product = db.execute(
            select(Product).options(joinedload(Product.inventory)).where(Product.id == product_id)
        ).scalar_one_or_none()
        available = product.inventory.available_quantity if (product and product.inventory) else 0
        if not product or not product.is_active or payload.quantity > available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Requested quantity exceeds available stock ({available}).",
            )
        item.quantity = payload.quantity

    cart.updated_at = utcnow()
    db.commit()
    return build_cart_response(db, customer.id)


@router.delete("/items/{product_id}", response_model=CartOut, dependencies=[Depends(require_csrf)])
def remove_cart_item(
    product_id: uuid.UUID,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartOut:
    """Remove a specific item from the customer's cart."""
    cart = get_or_create_cart(db, customer.id)
    item = db.execute(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
    ).scalar_one_or_none()
    if item:
        db.delete(item)
        cart.updated_at = utcnow()
        db.commit()
    return build_cart_response(db, customer.id)


@router.post("/sync", response_model=CartOut, dependencies=[Depends(require_csrf)])
def sync_guest_cart(
    payload: CartSyncIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartOut:
    """Safely merge local guest cart items into DB cart on login, clamping to live stock."""
    cart = get_or_create_cart(db, customer.id)
    for entry in payload.items:
        product = db.execute(
            select(Product)
            .options(joinedload(Product.inventory))
            .where(Product.id == entry.product_id, Product.is_active.is_(True))
        ).scalar_one_or_none()
        if not product or not product.inventory or product.inventory.available_quantity <= 0:
            continue
        max_avail = product.inventory.available_quantity
        existing = db.execute(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product.id)
        ).scalar_one_or_none()
        merged_qty = min(max_avail, (existing.quantity if existing else 0) + entry.quantity)
        if merged_qty > 0:
            if existing:
                existing.quantity = merged_qty
            else:
                db.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=merged_qty))
    cart.updated_at = utcnow()
    db.commit()
    return build_cart_response(db, customer.id)

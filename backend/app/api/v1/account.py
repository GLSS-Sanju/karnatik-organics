"""Customer account profile and saved delivery addresses (strict owner isolation)."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_customer, require_csrf
from app.api.v1.products import _to_product_summary
from app.core.database import get_db, utcnow
from app.core.security import hash_lookup_key
from app.models.operations import CustomerNotification
from app.models.order import Address, CustomerPaymentPreference, Order, OrderItem
from app.models.product import Product, WishlistItem
from app.models.user import CustomerProfile, User
from app.schemas.admin import CustomerNotificationOut
from app.schemas.auth import (
    AddressIn,
    AddressOut,
    CustomerMeOut,
    CustomerPaymentPrefIn,
    CustomerPaymentPrefOut,
    CustomerProfileUpdate,
)
from app.schemas.product import ProductSummaryOut, WishlistItemOut

router = APIRouter(prefix="/account", tags=["customer-account"])


@router.get("/profile", response_model=CustomerMeOut)
def get_profile(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CustomerMeOut:
    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == customer.id)
    ).scalar_one()
    return CustomerMeOut(
        id=customer.id,
        email=customer.email,
        full_name=profile.full_name,
        username=profile.username,
        mobile_number=profile.mobile_number,
        is_active=customer.is_active,
        created_at=customer.created_at,
    )


@router.patch("/profile", response_model=CustomerMeOut, dependencies=[Depends(require_csrf)])
def update_profile(
    payload: CustomerProfileUpdate,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CustomerMeOut:
    """Update permitted customer profile fields (name, username, and mobile)."""
    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == customer.id)
    ).scalar_one()
    if payload.username is not None:
        if payload.username == "":
            profile.username = None
            profile.username_hash = None
        else:
            uhash = hash_lookup_key(payload.username, purpose="customer_username")
            existing = db.execute(
                select(CustomerProfile.id).where(
                    CustomerProfile.username_hash == uhash,
                    CustomerProfile.id != profile.id,
                )
            ).first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="That username is already taken. Please choose another.",
                )
            profile.username = payload.username
            profile.username_hash = uhash
    profile.full_name = payload.full_name
    profile.mobile_number = payload.mobile_number
    profile.updated_at = utcnow()
    db.commit()
    db.refresh(profile)

    return CustomerMeOut(
        id=customer.id,
        email=customer.email,
        full_name=profile.full_name,
        username=profile.username,
        mobile_number=profile.mobile_number,
        is_active=customer.is_active,
        created_at=customer.created_at,
    )


@router.get("/addresses", response_model=List[AddressOut])
def list_addresses(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> List[AddressOut]:
    rows = db.execute(
        select(Address)
        .where(Address.user_id == customer.id)
        .order_by(Address.is_default.desc(), Address.created_at.desc())
    ).scalars().all()
    return [AddressOut.model_validate(a) for a in rows]


@router.post(
    "/addresses",
    response_model=AddressOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_address(
    payload: AddressIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> AddressOut:
    if payload.is_default:
        for existing in db.execute(
            select(Address).where(Address.user_id == customer.id)
        ).scalars():
            existing.is_default = False

    addr = Address(
        user_id=customer.id,
        recipient_name=payload.recipient_name,
        mobile_number=payload.mobile_number,
        address_line1=payload.address_line1,
        address_line2=payload.address_line2,
        landmark=payload.landmark,
        city=payload.city,
        state=payload.state,
        postal_code=payload.postal_code,
        is_default=payload.is_default,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return AddressOut.model_validate(addr)


@router.patch("/addresses/{address_id}", response_model=AddressOut, dependencies=[Depends(require_csrf)])
def update_address(
    address_id: uuid.UUID,
    payload: AddressIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> AddressOut:
    addr = db.execute(
        select(Address).where(Address.id == address_id, Address.user_id == customer.id)
    ).scalar_one_or_none()
    if not addr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found.")

    if payload.is_default:
        for existing in db.execute(
            select(Address).where(Address.user_id == customer.id, Address.id != address_id)
        ).scalars():
            existing.is_default = False

    addr.recipient_name = payload.recipient_name
    addr.mobile_number = payload.mobile_number
    addr.address_line1 = payload.address_line1
    addr.address_line2 = payload.address_line2
    addr.landmark = payload.landmark
    addr.city = payload.city
    addr.state = payload.state
    addr.postal_code = payload.postal_code
    addr.is_default = payload.is_default
    addr.updated_at = utcnow()
    db.commit()
    db.refresh(addr)
    return AddressOut.model_validate(addr)


@router.delete("/addresses/{address_id}", dependencies=[Depends(require_csrf)])
def delete_address(
    address_id: uuid.UUID,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    addr = db.execute(
        select(Address).where(Address.id == address_id, Address.user_id == customer.id)
    ).scalar_one_or_none()
    if not addr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found.")
    db.delete(addr)
    db.commit()
    return {"message": "Address deleted."}


@router.get("/wishlist", response_model=List[WishlistItemOut])
def get_wishlist(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> List[WishlistItemOut]:
    rows = (
        db.execute(
            select(WishlistItem)
            .options(
                joinedload(WishlistItem.product).joinedload(Product.category),
                joinedload(WishlistItem.product).joinedload(Product.images),
                joinedload(WishlistItem.product).joinedload(Product.inventory),
            )
            .where(WishlistItem.user_id == customer.id)
            .order_by(WishlistItem.created_at.desc())
        )
        .unique()
        .scalars()
        .all()
    )
    return [
        WishlistItemOut(product=_to_product_summary(w.product), added_at=w.created_at)
        for w in rows
        if w.product and w.product.is_active
    ]


@router.post("/wishlist/{product_id}", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def add_to_wishlist(
    product_id: uuid.UUID,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    prod = db.execute(
        select(Product).where(Product.id == product_id, Product.is_active.is_(True))
    ).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    existing = db.execute(
        select(WishlistItem).where(WishlistItem.user_id == customer.id, WishlistItem.product_id == product_id)
    ).scalar_one_or_none()
    if not existing:
        db.add(WishlistItem(user_id=customer.id, product_id=product_id))
        db.commit()
    return {"message": "Saved to wishlist."}


@router.delete("/wishlist/{product_id}", dependencies=[Depends(require_csrf)])
def remove_from_wishlist(
    product_id: uuid.UUID,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    existing = db.execute(
        select(WishlistItem).where(WishlistItem.user_id == customer.id, WishlistItem.product_id == product_id)
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        db.commit()
    return {"message": "Removed from wishlist."}


@router.get("/payment-preference", response_model=CustomerPaymentPrefOut)
def get_payment_preference(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CustomerPaymentPrefOut:
    pref = db.execute(
        select(CustomerPaymentPreference).where(CustomerPaymentPreference.user_id == customer.id)
    ).scalar_one_or_none()
    if not pref:
        return CustomerPaymentPrefOut(preferred_method="cod", saved_upi_vpa=None, updated_at=None)
    return CustomerPaymentPrefOut(
        preferred_method=pref.preferred_method,
        saved_upi_vpa=pref.saved_upi_vpa,
        updated_at=pref.updated_at,
    )


@router.put("/payment-preference", response_model=CustomerPaymentPrefOut, dependencies=[Depends(require_csrf)])
def update_payment_preference(
    payload: CustomerPaymentPrefIn,
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CustomerPaymentPrefOut:
    pref = db.execute(
        select(CustomerPaymentPreference).where(CustomerPaymentPreference.user_id == customer.id)
    ).scalar_one_or_none()
    now = utcnow()
    if not pref:
        pref = CustomerPaymentPreference(
            user_id=customer.id,
            preferred_method=payload.preferred_method,
            saved_upi_vpa=payload.saved_upi_vpa,
            updated_at=now,
        )
        db.add(pref)
    else:
        pref.preferred_method = payload.preferred_method
        pref.saved_upi_vpa = payload.saved_upi_vpa
        pref.updated_at = now
    db.commit()
    db.refresh(pref)
    return CustomerPaymentPrefOut(
        preferred_method=pref.preferred_method,
        saved_upi_vpa=pref.saved_upi_vpa,
        updated_at=pref.updated_at,
    )


@router.get("/notifications", response_model=List[CustomerNotificationOut])
def get_my_notifications(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> List[CustomerNotificationOut]:
    rows = db.execute(
        select(CustomerNotification)
        .where(CustomerNotification.user_id == customer.id)
        .order_by(CustomerNotification.created_at.desc())
        .limit(50)
    ).scalars().all()
    return [
        CustomerNotificationOut(
            id=n.id,
            order_id=n.order_id,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at,
        )
        for n in rows
    ]


@router.post("/notifications/read-all", dependencies=[Depends(require_csrf)])
def mark_my_notifications_read(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> dict:
    for row in db.execute(
        select(CustomerNotification).where(
            CustomerNotification.user_id == customer.id,
            CustomerNotification.is_read.is_(False),
        )
    ).scalars():
        row.is_read = True
    db.commit()
    return {"message": "Notifications marked as read."}


@router.get("/buy-again", response_model=List[ProductSummaryOut])
def get_buy_again_products(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> List[ProductSummaryOut]:
    """Return unique active soaps previously purchased by this customer."""
    orders = db.execute(
        select(Order.id)
        .where(Order.user_id == customer.id, Order.status != "cancelled")
        .order_by(Order.created_at.desc())
    ).scalars().all()
    if not orders:
        return []
    pids = list(
        dict.fromkeys(
            db.execute(
                select(OrderItem.product_id).where(OrderItem.order_id.in_(orders))
            ).scalars().all()
        )
    )
    if not pids:
        return []
    products = (
        db.execute(
            select(Product)
            .options(
                joinedload(Product.category),
                joinedload(Product.images),
                joinedload(Product.inventory),
            )
            .where(Product.id.in_(pids), Product.is_active.is_(True))
        )
        .unique()
        .scalars()
        .all()
    )
    return [_to_product_summary(p) for p in products]

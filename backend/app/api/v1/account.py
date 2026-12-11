"""Customer account profile and saved delivery addresses (strict owner isolation)."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_customer, require_csrf
from app.core.database import get_db, utcnow
from app.models.order import Address
from app.models.user import CustomerProfile, User
from app.schemas.auth import AddressIn, AddressOut, CustomerMeOut, CustomerProfileUpdate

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
    """Update permitted customer profile fields (name and mobile)."""
    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == customer.id)
    ).scalar_one()
    profile.full_name = payload.full_name
    profile.mobile_number = payload.mobile_number
    profile.updated_at = utcnow()
    db.commit()
    db.refresh(profile)

    return CustomerMeOut(
        id=customer.id,
        email=customer.email,
        full_name=profile.full_name,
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

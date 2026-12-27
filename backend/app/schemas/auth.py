"""Authentication, customer profile, address, and admin identity schemas."""

import re
import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.security import normalize_email_address, sanitize_text

MOBILE_RE = re.compile(r"^(?:\+91[\-\s]?)?[6-9]\d{9}$")
PINCODE_RE = re.compile(r"^[1-9]\d{5}$")


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=254)
    mobile_number: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)
    terms_accepted: bool

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = sanitize_text(v)
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return normalize_email_address(v)

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        cleaned = re.sub(r"\s+", "", v.strip())
        if not MOBILE_RE.match(cleaned):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        return cleaned

    @model_validator(mode="after")
    def verify_passwords_and_terms(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        if not self.terms_accepted:
            raise ValueError("You must accept the Terms and Conditions to register.")
        return self


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False
    totp_code: Optional[str] = Field(default=None, max_length=12)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" in cleaned:
            return normalize_email_address(cleaned, allow_local=True)
        if not re.match(r"^[a-z0-9._-]{3,60}$", cleaned):
            raise ValueError("Enter a valid email address or username.")
        return cleaned


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return normalize_email_address(v, allow_local=True)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)

    @model_validator(mode="after")
    def verify_match(self) -> "ResetPasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(min_length=10, max_length=128)

    @model_validator(mode="after")
    def verify_match(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("New passwords do not match.")
        return self


class CustomerProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    mobile_number: str = Field(min_length=10, max_length=20)
    username: Optional[str] = Field(default=None, max_length=60)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = sanitize_text(v)
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("username")
    @classmethod
    def clean_username(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().lower()
        if not cleaned:
            return ""
        if not re.match(r"^[a-z0-9._-]{3,60}$", cleaned):
            raise ValueError("Username must be 3-60 characters (letters, numbers, ., _, -).")
        return cleaned

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        cleaned = re.sub(r"\s+", "", v.strip())
        if not MOBILE_RE.match(cleaned):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        return cleaned


class CustomerMeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    username: Optional[str] = None
    mobile_number: str
    is_active: bool
    created_at: datetime


class AddressIn(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=120)
    mobile_number: str = Field(min_length=10, max_length=20)
    address_line1: str = Field(min_length=5, max_length=255)
    address_line2: Optional[str] = Field(default=None, max_length=255)
    landmark: Optional[str] = Field(default=None, max_length=150)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(default="Karnataka", min_length=2, max_length=100)
    postal_code: str = Field(min_length=6, max_length=10)
    is_default: bool = False

    @field_validator("recipient_name", "address_line1", "city", "state")
    @classmethod
    def clean_required(cls, v: str) -> str:
        cleaned = sanitize_text(v)
        if len(cleaned) < 2:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("address_line2", "landmark")
    @classmethod
    def clean_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = sanitize_text(v)
        return cleaned or None

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        cleaned = re.sub(r"\s+", "", v.strip())
        if not MOBILE_RE.match(cleaned):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        return cleaned

    @field_validator("postal_code")
    @classmethod
    def validate_pin(cls, v: str) -> str:
        cleaned = v.strip()
        if not PINCODE_RE.match(cleaned):
            raise ValueError("Enter a valid 6-digit Indian PIN code.")
        return cleaned


class AddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_name: str
    mobile_number: str
    address_line1: str
    address_line2: Optional[str] = None
    landmark: Optional[str] = None
    city: str
    state: str
    postal_code: str
    is_default: bool
    created_at: datetime


class AdminLoginRequest(BaseModel):
    email: str = Field(min_length=2, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    totp_code: Optional[str] = Field(default=None, max_length=12)

    @field_validator("email")
    @classmethod
    def normalize_identifier(cls, v: str) -> str:
        cleaned = sanitize_text(v).strip().lower()
        if "@" in cleaned:
            return normalize_email_address(cleaned, allow_local=True)
        if not re.match(r"^[a-z0-9._-]{2,60}$", cleaned):
            raise ValueError("Enter a valid admin email or username.")
        return cleaned


class AdminMeOut(BaseModel):
    id: uuid.UUID
    email: str
    username: Optional[str] = None
    display_name: str
    role: str
    permissions: List[str]
    totp_enabled: bool


class AdminUpdateCredentialsIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    display_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, min_length=5, max_length=254)
    username: Optional[str] = Field(default=None, min_length=3, max_length=60)
    new_password: Optional[str] = Field(default=None, min_length=10, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=10, max_length=128)
    totp_code: Optional[str] = Field(default=None, max_length=12)

    @field_validator("display_name")
    @classmethod
    def clean_disp(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None

    @field_validator("email")
    @classmethod
    def norm_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return normalize_email_address(v, allow_local=True)

    @field_validator("username")
    @classmethod
    def norm_username(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = sanitize_text(v).strip().lower()
        if not re.match(r"^[a-z0-9._-]{3,60}$", cleaned):
            raise ValueError("Username must be 3-60 characters (letters, numbers, ., _, -).")
        return cleaned

    @model_validator(mode="after")
    def validate_password_pair(self) -> "AdminUpdateCredentialsIn":
        if self.new_password or self.confirm_password:
            if self.new_password != self.confirm_password:
                raise ValueError("New passwords do not match.")
        return self


class AdminCreateIn(BaseModel):
    display_name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=3, max_length=60)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=10, max_length=128)
    role_name: str = Field(default="store_manager", pattern="^(super_admin|store_manager|order_staff)$")
    is_active: bool = True
    custom_permissions: Optional[List[str]] = None

    @field_validator("display_name")
    @classmethod
    def clean_disp(cls, v: str) -> str:
        return sanitize_text(v)

    @field_validator("email")
    @classmethod
    def norm_email(cls, v: str) -> str:
        return normalize_email_address(v, allow_local=True)

    @field_validator("username")
    @classmethod
    def norm_username(cls, v: str) -> str:
        cleaned = sanitize_text(v).strip().lower()
        if not re.match(r"^[a-z0-9._-]{3,60}$", cleaned):
            raise ValueError("Username must be 3-60 characters (letters, numbers, ., _, -).")
        return cleaned


class AdminAccountUpdateIn(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    username: Optional[str] = Field(default=None, min_length=3, max_length=60)
    role_name: Optional[str] = Field(default=None, pattern="^(super_admin|store_manager|order_staff)$")
    is_active: Optional[bool] = None
    new_password: Optional[str] = Field(default=None, min_length=10, max_length=128)
    custom_permissions: Optional[List[str]] = None
    use_role_defaults: bool = False

    @field_validator("display_name")
    @classmethod
    def clean_disp(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v) if v is not None else None

    @field_validator("username")
    @classmethod
    def norm_username(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = sanitize_text(v).strip().lower()
        if not re.match(r"^[a-z0-9._-]{3,60}$", cleaned):
            raise ValueError("Username must be 3-60 characters (letters, numbers, ., _, -).")
        return cleaned


class AdminAccountOut(BaseModel):
    id: uuid.UUID
    email: str
    username: Optional[str] = None
    display_name: str
    role: str
    is_active: bool
    totp_enabled: bool
    custom_permissions: Optional[List[str]] = None
    effective_permissions: List[str] = Field(default_factory=list)
    last_login_at: Optional[datetime] = None
    created_at: datetime


class CustomerPaymentPrefIn(BaseModel):
    preferred_method: str = Field(default="cod", pattern="^(cod|upi_manual)$")
    saved_upi_vpa: Optional[str] = Field(default=None, max_length=120)

    @field_validator("saved_upi_vpa")
    @classmethod
    def clean_vpa(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = sanitize_text(v).strip()
        if "@" not in cleaned or " " in cleaned:
            raise ValueError("Enter a valid UPI ID (example: name@okicici).")
        return cleaned


class CustomerPaymentPrefOut(BaseModel):
    preferred_method: str
    saved_upi_vpa: Optional[str] = None
    updated_at: Optional[datetime] = None


class TOTPSetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class TOTPVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=10)

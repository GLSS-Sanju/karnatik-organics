"""Identity, customer profile, admin RBAC, session, and password reset models."""

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, JSON, String, Uuid, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.crypto_types import ProtectedText
from app.core.database import Base, utcnow
from app.core.security import decrypt_pii, hash_lookup_key


class User(Base):
    """Core identity account for both customers and administrators."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("user_type IN ('customer', 'admin')", name="ck_users_user_type"),
        Index("ix_users_email_hash", "email_hash"),
        Index("ix_users_type_active_created", "user_type", "is_active", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    email_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    user_type: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    customer_profile: Mapped[Optional["CustomerProfile"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    admin_user: Mapped[Optional["AdminUser"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    sessions: Mapped[List["UserSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    addresses: Mapped[List["Address"]] = relationship(  # type: ignore[name-defined]
        back_populates="user", cascade="all, delete-orphan"
    )
    cart: Mapped[Optional["Cart"]] = relationship(  # type: ignore[name-defined]
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    orders: Mapped[List["Order"]] = relationship(  # type: ignore[name-defined]
        back_populates="user", foreign_keys="[Order.user_id]"
    )


class CustomerProfile(Base):
    """Customer-specific personal profile details."""

    __tablename__ = "customer_profiles"
    __table_args__ = (
        Index("ix_customer_profiles_mobile_hash", "mobile_hash"),
        Index("ix_customer_profiles_username_hash", "username_hash", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    full_name: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    username_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True)
    mobile_number: Mapped[str] = mapped_column(ProtectedText, nullable=False)
    mobile_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    terms_accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user: Mapped["User"] = relationship(back_populates="customer_profile")


class Role(Base):
    """Administrator RBAC role."""

    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)

    role_permissions: Mapped[List["RolePermission"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )
    admin_users: Mapped[List["AdminUser"]] = relationship(back_populates="role")


class Permission(Base):
    """Granular administrative permission code."""

    __tablename__ = "permissions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)

    role_permissions: Mapped[List["RolePermission"]] = relationship(
        back_populates="permission", cascade="all, delete-orphan"
    )


class RolePermission(Base):
    """Join table assigning permissions to roles."""

    __tablename__ = "role_permissions"

    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )
    permission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True
    )

    role: Mapped["Role"] = relationship(back_populates="role_permissions")
    permission: Mapped["Permission"] = relationship(back_populates="role_permissions")


class AdminUser(Base):
    """Administrator & authorized staff profile with RBAC role, optional username, and TOTP."""

    __tablename__ = "admin_users"
    __table_args__ = (Index("ix_admin_users_username_hash", "username_hash"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    username: Mapped[Optional[str]] = mapped_column(ProtectedText, nullable=True)
    username_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True)
    totp_secret_encrypted: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    custom_permissions: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user: Mapped["User"] = relationship(back_populates="admin_user")
    role: Mapped["Role"] = relationship(back_populates="admin_users")


class UserSession(Base):
    """Server-side revocable session store (hashes of HttpOnly cookie secrets)."""

    __tablename__ = "user_sessions"
    __table_args__ = (
        CheckConstraint("session_scope IN ('customer', 'admin')", name="ck_user_sessions_scope"),
        Index("ix_user_sessions_expires_at", "expires_at"),
        Index("ix_user_sessions_user_id", "user_id"),
        Index(
            "ix_user_sessions_active_lookup",
            "user_id",
            "session_scope",
            "revoked_at",
            "expires_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    session_scope: Mapped[str] = mapped_column(String(20), nullable=False)
    remember_me: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="sessions")


class PasswordResetToken(Base):
    """Single-use, time-limited password reset token hashes."""

    __tablename__ = "password_reset_tokens"
    __table_args__ = (Index("ix_password_reset_tokens_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


@event.listens_for(User, "before_insert")
@event.listens_for(User, "before_update")
def _sync_user_email_hash(_mapper, _connection, target: User) -> None:
    if target.email:
        plain = decrypt_pii(target.email) or ""
        target.email_hash = hash_lookup_key(plain, purpose="email")


@event.listens_for(CustomerProfile, "before_insert")
@event.listens_for(CustomerProfile, "before_update")
def _sync_customer_mobile_hash(_mapper, _connection, target: CustomerProfile) -> None:
    if target.mobile_number:
        plain = decrypt_pii(target.mobile_number) or ""
        target.mobile_hash = hash_lookup_key(plain, purpose="mobile")
    if target.username:
        plain_u = (decrypt_pii(target.username) or "").strip().lower()
        target.username_hash = hash_lookup_key(plain_u, purpose="customer_username") if plain_u else None
    else:
        target.username_hash = None


@event.listens_for(AdminUser, "before_insert")
@event.listens_for(AdminUser, "before_update")
def _sync_admin_username_hash(_mapper, _connection, target: AdminUser) -> None:
    if target.username:
        plain = (decrypt_pii(target.username) or "").strip()
        target.username_hash = hash_lookup_key(plain, purpose="admin_username") if plain else None
    else:
        target.username_hash = None

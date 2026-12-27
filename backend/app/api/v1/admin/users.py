"""Admin account creation, RBAC role updates, and status management (super_admin)."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import (
    AdminPrincipal,
    SUPER_ADMIN_ONLY_PERMISSIONS,
    require_csrf,
    require_permission,
    resolve_admin_permissions,
    write_audit_log,
)
from app.core.database import get_db, utcnow
from app.core.security import hash_lookup_key, hash_password, validate_password_strength
from app.models.user import AdminUser, Permission, Role, RolePermission, User, UserSession
from app.schemas.auth import AdminAccountOut, AdminAccountUpdateIn, AdminCreateIn

router = APIRouter(prefix="/admin/users", tags=["admin-users"])


def _sanitize_custom_permissions(db: Session, role_name: str, raw: list[str] | None) -> list[str] | None:
    if role_name == "super_admin" or raw is None:
        return None
    valid_codes = {
        code
        for code in db.execute(select(Permission.code)).scalars().all()
        if code not in SUPER_ADMIN_ONLY_PERMISSIONS
    }
    return sorted({c for c in raw if isinstance(c, str) and c in valid_codes})


def _to_admin_out(user: User, admin_user: AdminUser) -> AdminAccountOut:
    effective = sorted(resolve_admin_permissions(admin_user))
    return AdminAccountOut(
        id=user.id,
        email=user.email,
        username=admin_user.username,
        display_name=admin_user.display_name,
        role=admin_user.role.name if admin_user.role else "order_staff",
        is_active=user.is_active,
        totp_enabled=admin_user.totp_enabled,
        custom_permissions=list(admin_user.custom_permissions) if admin_user.custom_permissions is not None else None,
        effective_permissions=effective,
        last_login_at=admin_user.last_login_at,
        created_at=user.created_at,
    )


@router.get("", response_model=List[AdminAccountOut])
def list_admin_accounts(
    _principal: AdminPrincipal = Depends(require_permission("admins.manage")),
    db: Session = Depends(get_db),
) -> List[AdminAccountOut]:
    rows = (
        db.execute(
            select(AdminUser)
            .options(
                joinedload(AdminUser.user),
                joinedload(AdminUser.role)
                .joinedload(Role.role_permissions)
                .joinedload(RolePermission.permission),
            )
            .order_by(AdminUser.created_at.asc())
        )
        .unique()
        .scalars()
        .all()
    )
    return [_to_admin_out(row.user, row) for row in rows if row.user]


@router.post(
    "",
    response_model=AdminAccountOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_admin_account(
    payload: AdminCreateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("admins.manage")),
    db: Session = Depends(get_db),
) -> AdminAccountOut:
    """Create another administrator or authorized staff account with username & password."""
    pw_err = validate_password_strength(payload.password, email=payload.email)
    if pw_err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=pw_err)
    if payload.username.lower() in payload.password.lower():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must not contain the admin username.",
        )

    email_digest = hash_lookup_key(payload.email, purpose="email")
    if db.execute(select(User.id).where(User.email_hash == email_digest)).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    uname_digest = hash_lookup_key(payload.username, purpose="admin_username")
    if db.execute(select(AdminUser.id).where(AdminUser.username_hash == uname_digest)).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An administrator with this username already exists.",
        )

    role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role specified.")

    user = User(
        email=payload.email,
        email_hash=email_digest,
        password_hash=hash_password(payload.password),
        user_type="admin",
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()

    clean_custom = _sanitize_custom_permissions(db, role.name, payload.custom_permissions)
    admin_user = AdminUser(
        user_id=user.id,
        role_id=role.id,
        display_name=payload.display_name,
        username=payload.username,
        username_hash=uname_digest,
        custom_permissions=clean_custom,
    )
    db.add(admin_user)
    db.flush()

    write_audit_log(
        db,
        action="admin.account_created",
        resource_type="admin_user",
        resource_id=str(user.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"role": role.name, "username_hash": uname_digest[:16]},
        request=request,
    )
    db.commit()

    loaded = (
        db.execute(
            select(AdminUser)
            .options(
                joinedload(AdminUser.user),
                joinedload(AdminUser.role)
                .joinedload(Role.role_permissions)
                .joinedload(RolePermission.permission),
            )
            .where(AdminUser.id == admin_user.id)
        )
        .unique()
        .scalar_one()
    )
    return _to_admin_out(loaded.user, loaded)


@router.patch("/{user_id}", response_model=AdminAccountOut, dependencies=[Depends(require_csrf)])
def update_admin_account(
    user_id: uuid.UUID,
    payload: AdminAccountUpdateIn,
    request: Request,
    principal: AdminPrincipal = Depends(require_permission("admins.manage")),
    db: Session = Depends(get_db),
) -> AdminAccountOut:
    """Update admin role, status, display name, or reset another admin's password safely."""
    admin_user = (
        db.execute(
            select(AdminUser)
            .options(joinedload(AdminUser.user), joinedload(AdminUser.role))
            .where(AdminUser.user_id == user_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not admin_user or not admin_user.user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin account not found.")

    if user_id == principal.user.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot deactivate your own currently signed-in admin account.",
        )

    if payload.display_name is not None:
        admin_user.display_name = payload.display_name

    if payload.username is not None:
        new_uh = hash_lookup_key(payload.username, purpose="admin_username")
        if new_uh != admin_user.username_hash:
            conflict = db.execute(
                select(AdminUser.id).where(
                    AdminUser.username_hash == new_uh,
                    AdminUser.id != admin_user.id,
                )
            ).first()
            if conflict:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Another administrator already uses this username.",
                )
            admin_user.username = payload.username
            admin_user.username_hash = new_uh

    if payload.role_name is not None:
        if user_id == principal.user.id and payload.role_name != principal.role_name:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You cannot downgrade your own active administrator role.",
            )
        new_role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
        if not new_role:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role.")
        admin_user.role_id = new_role.id
        if new_role.name == "super_admin":
            admin_user.custom_permissions = None

    effective_role_name = payload.role_name or (admin_user.role.name if admin_user.role else "")
    if payload.use_role_defaults or effective_role_name == "super_admin":
        admin_user.custom_permissions = None
    elif payload.custom_permissions is not None:
        admin_user.custom_permissions = _sanitize_custom_permissions(
            db, effective_role_name, payload.custom_permissions
        )

    if payload.is_active is not None:
        if not payload.is_active and admin_user.role and admin_user.role.name == "super_admin":
            other_active_super = db.execute(
                select(AdminUser.id)
                .join(User, User.id == AdminUser.user_id)
                .join(Role, Role.id == AdminUser.role_id)
                .where(
                    Role.name == "super_admin",
                    User.is_active.is_(True),
                    User.id != user_id,
                )
            ).first()
            if not other_active_super:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="At least one active super_admin account must remain enabled.",
                )
        admin_user.user.is_active = payload.is_active
        if not payload.is_active:
            for sess in db.execute(
                select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            ).scalars():
                sess.revoked_at = utcnow()

    if payload.new_password:
        pw_err = validate_password_strength(payload.new_password, email=admin_user.user.email)
        if pw_err:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=pw_err)
        uname_plain = (admin_user.username or "").lower()
        if uname_plain and len(uname_plain) >= 3 and uname_plain in payload.new_password.lower():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Password must not contain the admin username.",
            )
        admin_user.user.password_hash = hash_password(payload.new_password)
        for sess in db.execute(
            select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        ).scalars():
            sess.revoked_at = utcnow()

    admin_user.updated_at = utcnow()
    admin_user.user.updated_at = utcnow()

    write_audit_log(
        db,
        action="admin.account_updated",
        resource_type="admin_user",
        resource_id=str(user_id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        details={"is_active": admin_user.user.is_active, "role_id": str(admin_user.role_id)},
        request=request,
    )
    db.commit()

    refreshed = (
        db.execute(
            select(AdminUser)
            .options(
                joinedload(AdminUser.user),
                joinedload(AdminUser.role)
                .joinedload(Role.role_permissions)
                .joinedload(RolePermission.permission),
            )
            .where(AdminUser.user_id == user_id)
        )
        .unique()
        .scalar_one()
    )
    return _to_admin_out(refreshed.user, refreshed)

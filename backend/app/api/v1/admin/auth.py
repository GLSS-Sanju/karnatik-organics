"""Separate administrator authentication, optional TOTP MFA, and session management."""

from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import (
    AdminPrincipal,
    _resolve_active_session,
    clear_auth_cookies,
    get_current_admin,
    issue_csrf_cookie,
    require_csrf,
    set_session_cookie,
    write_audit_log,
)
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.rate_limit import get_client_ip, rate_limiter
from app.core.security import (
    ADMIN_SESSION_COOKIE,
    CSRF_COOKIE,
    build_totp_uri,
    encrypt_secret,
    generate_opaque_token,
    generate_totp_secret,
    hash_lookup_key,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)
from app.models.user import AdminUser, Role, RolePermission, User, UserSession
from app.schemas.auth import (
    AdminLoginRequest,
    AdminMeOut,
    AdminUpdateCredentialsIn,
    TOTPSetupOut,
    TOTPVerifyRequest,
)

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])


@router.post("/login", response_model=AdminMeOut, dependencies=[Depends(require_csrf)])
def admin_login(
    payload: AdminLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AdminMeOut:
    """Authenticate admin or staff account via email or username with strict rate limiting & TOTP."""
    ip = get_client_ip(request)
    identifier = payload.email.strip().lower()
    is_email = "@" in identifier
    ident_digest = hash_lookup_key(identifier, purpose="email" if is_email else "admin_username")
    rate_limiter.check("admin_login_ip", ip, max_requests=10, window_seconds=300)
    rate_limiter.check("admin_login_acct", f"{ip}:{ident_digest[:16]}", max_requests=5, window_seconds=300)

    user: Optional[User] = None
    if is_email:
        user = db.execute(
            select(User).where(User.email_hash == ident_digest, User.user_type == "admin")
        ).scalar_one_or_none()
    else:
        matched_admin = db.execute(
            select(AdminUser).where(AdminUser.username_hash == ident_digest)
        ).scalar_one_or_none()
        if matched_admin:
            user = db.execute(
                select(User).where(User.id == matched_admin.user_id, User.user_type == "admin")
            ).scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        write_audit_log(
            db,
            action="admin.login_failed",
            resource_type="admin_auth",
            details={"ident_hash": ident_digest[:16]},
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid administrator credentials.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account is disabled.",
        )

    admin_user = (
        db.execute(
            select(AdminUser)
            .options(
                joinedload(AdminUser.role)
                .joinedload(Role.role_permissions)
                .joinedload(RolePermission.permission)
            )
            .where(AdminUser.user_id == user.id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not admin_user or not admin_user.role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role is missing.",
        )

    if admin_user.totp_enabled:
        if not payload.totp_code:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="TOTP verification code required.",
            )
        if not verify_totp_code(admin_user.totp_secret_encrypted, payload.totp_code):
            write_audit_log(
                db,
                action="admin.login_totp_failed",
                resource_type="admin_auth",
                actor_user_id=user.id,
                actor_role=admin_user.role.name,
                request=request,
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid TOTP verification code.",
            )

    settings = get_settings()
    ttl_seconds = settings.session_admin_hours * 3600
    raw_session = generate_opaque_token(32)
    now = utcnow()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(raw_session),
            session_scope="admin",
            remember_me=False,
            ip_address=ip,
            user_agent=(request.headers.get("user-agent") or "")[:500],
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
    )
    admin_user.last_login_at = now
    write_audit_log(
        db,
        action="admin.login_success",
        resource_type="admin_auth",
        resource_id=str(user.id),
        actor_user_id=user.id,
        actor_role=admin_user.role.name,
        request=request,
    )
    db.commit()

    set_session_cookie(response, ADMIN_SESSION_COOKIE, raw_session, ttl_seconds, same_site="strict")
    issue_csrf_cookie(response, token=request.cookies.get(CSRF_COOKIE))

    perms = sorted(rp.permission.code for rp in admin_user.role.role_permissions)
    return AdminMeOut(
        id=user.id,
        email=user.email,
        username=admin_user.username,
        display_name=admin_user.display_name,
        role=admin_user.role.name,
        permissions=perms,
        totp_enabled=admin_user.totp_enabled,
    )


@router.post("/logout", dependencies=[Depends(require_csrf)])
def admin_logout(
    response: Response,
    db: Session = Depends(get_db),
    raw_token: Optional[str] = Cookie(default=None, alias=ADMIN_SESSION_COOKIE),
) -> dict:
    """Revoke admin session cookie on the server."""
    if raw_token:
        session = db.execute(
            select(UserSession).where(
                UserSession.token_hash == hash_token(raw_token),
                UserSession.session_scope == "admin",
                UserSession.revoked_at.is_(None),
            )
        ).scalar_one_or_none()
        if session:
            session.revoked_at = utcnow()
            db.commit()

    clear_auth_cookies(response, ADMIN_SESSION_COOKIE)
    return {"message": "Admin logged out."}


@router.get("/session")
def admin_session_status(
    db: Session = Depends(get_db),
    raw_token: Optional[str] = Cookie(default=None, alias=ADMIN_SESSION_COOKIE),
) -> dict:
    """Non-401 SPA bootstrap check for admin console."""
    session = _resolve_active_session(db, raw_token, "admin")
    if not session or session.user.user_type != "admin":
        return {"authenticated": False, "admin": None}
    admin_user = (
        db.execute(
            select(AdminUser)
            .options(
                joinedload(AdminUser.role)
                .joinedload(Role.role_permissions)
                .joinedload(RolePermission.permission)
            )
            .where(AdminUser.user_id == session.user.id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not admin_user or not admin_user.role:
        return {"authenticated": False, "admin": None}
    perms = sorted(rp.permission.code for rp in admin_user.role.role_permissions)
    return {
        "authenticated": True,
        "admin": AdminMeOut(
            id=session.user.id,
            email=session.user.email,
            username=admin_user.username,
            display_name=admin_user.display_name,
            role=admin_user.role.name,
            permissions=perms,
            totp_enabled=admin_user.totp_enabled,
        ).model_dump(mode="json"),
    }


@router.get("/me", response_model=AdminMeOut)
def get_admin_me(principal: AdminPrincipal = Depends(get_current_admin)) -> AdminMeOut:
    """Return authenticated admin profile and RBAC permissions."""
    return AdminMeOut(
        id=principal.user.id,
        email=principal.user.email,
        username=principal.admin_user.username,
        display_name=principal.admin_user.display_name,
        role=principal.role_name,
        permissions=sorted(principal.permissions),
        totp_enabled=principal.admin_user.totp_enabled,
    )


@router.patch("/credentials", response_model=AdminMeOut, dependencies=[Depends(require_csrf)])
def update_own_admin_credentials(
    payload: AdminUpdateCredentialsIn,
    request: Request,
    principal: AdminPrincipal = Depends(get_current_admin),
    db: Session = Depends(get_db),
    raw_token: Optional[str] = Cookie(default=None, alias=ADMIN_SESSION_COOKIE),
) -> AdminMeOut:
    """Allow an authenticated admin to update own username, email, display name, and password."""
    user = db.execute(select(User).where(User.id == principal.user.id)).scalar_one()
    admin_user = db.execute(select(AdminUser).where(AdminUser.user_id == user.id)).scalar_one()

    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    if admin_user.totp_enabled and not verify_totp_code(admin_user.totp_secret_encrypted, payload.totp_code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid TOTP 2FA code required to update administrator credentials.",
        )

    changed_fields = []
    if payload.display_name and payload.display_name != admin_user.display_name:
        admin_user.display_name = payload.display_name
        changed_fields.append("display_name")

    if payload.email:
        new_eh = hash_lookup_key(payload.email, purpose="email")
        if new_eh != user.email_hash:
            conflict = db.execute(select(User.id).where(User.email_hash == new_eh, User.id != user.id)).first()
            if conflict:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Another account already uses this email address.",
                )
            user.email = payload.email
            user.email_hash = new_eh
            changed_fields.append("email")

    if payload.username:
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
            changed_fields.append("username")

    if payload.new_password:
        pw_err = validate_password_strength(payload.new_password, email=user.email)
        if pw_err:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=pw_err)
        uname_plain = (admin_user.username or "").lower()
        if uname_plain and len(uname_plain) >= 3 and uname_plain in payload.new_password.lower():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Password must not contain your admin username.",
            )
        user.password_hash = hash_password(payload.new_password)
        changed_fields.append("password")

        # Revoke other sessions when password changes
        current_digest = hash_token(raw_token) if raw_token else None
        for sess in db.execute(
            select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        ).scalars():
            if not current_digest or sess.token_hash != current_digest:
                sess.revoked_at = utcnow()

    now = utcnow()
    user.updated_at = now
    admin_user.updated_at = now
    write_audit_log(
        db,
        action="admin.credentials_updated",
        resource_type="admin_user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        actor_role=principal.role_name,
        details={"changed_fields": changed_fields},
        request=request,
    )
    db.commit()
    return AdminMeOut(
        id=user.id,
        email=user.email,
        username=admin_user.username,
        display_name=admin_user.display_name,
        role=principal.role_name,
        permissions=sorted(principal.permissions),
        totp_enabled=admin_user.totp_enabled,
    )


@router.post("/totp/setup", response_model=TOTPSetupOut, dependencies=[Depends(require_csrf)])
def setup_totp(
    request: Request,
    principal: AdminPrincipal = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> TOTPSetupOut:
    """Generate encrypted TOTP secret awaiting verification."""
    ip = get_client_ip(request)
    rate_limiter.check("admin_totp_op", f"{ip}:{principal.user.id}", max_requests=6, window_seconds=300)
    secret = generate_totp_secret()
    principal.admin_user.totp_secret_encrypted = encrypt_secret(secret)
    principal.admin_user.totp_enabled = False
    db.commit()
    return TOTPSetupOut(
        secret=secret,
        otpauth_uri=build_totp_uri(secret, principal.user.email),
    )


@router.post("/totp/verify", dependencies=[Depends(require_csrf)])
def verify_and_enable_totp(
    payload: TOTPVerifyRequest,
    request: Request,
    principal: AdminPrincipal = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Confirm 6-digit TOTP code and activate 2FA on this admin account."""
    ip = get_client_ip(request)
    rate_limiter.check("admin_totp_op", f"{ip}:{principal.user.id}", max_requests=6, window_seconds=300)
    if not verify_totp_code(principal.admin_user.totp_secret_encrypted, payload.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP code. Check your authenticator app clock and retry.",
        )
    principal.admin_user.totp_enabled = True
    write_audit_log(
        db,
        action="admin.totp_enabled",
        resource_type="admin_user",
        resource_id=str(principal.user.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        request=request,
    )
    db.commit()
    return {"message": "Two-factor authentication enabled."}


@router.post("/totp/disable", dependencies=[Depends(require_csrf)])
def disable_totp(
    payload: TOTPVerifyRequest,
    request: Request,
    principal: AdminPrincipal = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Disable TOTP MFA after confirming a valid current TOTP code."""
    ip = get_client_ip(request)
    rate_limiter.check("admin_totp_op", f"{ip}:{principal.user.id}", max_requests=6, window_seconds=300)
    if not principal.admin_user.totp_enabled:
        return {"message": "Two-factor authentication is already disabled."}
    if not verify_totp_code(principal.admin_user.totp_secret_encrypted, payload.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid TOTP code required to disable 2FA.",
        )
    principal.admin_user.totp_enabled = False
    principal.admin_user.totp_secret_encrypted = None
    write_audit_log(
        db,
        action="admin.totp_disabled",
        resource_type="admin_user",
        resource_id=str(principal.user.id),
        actor_user_id=principal.user.id,
        actor_role=principal.role_name,
        request=request,
    )
    db.commit()
    return {"message": "Two-factor authentication disabled."}

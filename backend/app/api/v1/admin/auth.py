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
    hash_token,
    verify_password,
    verify_totp_code,
)
from app.models.user import AdminUser, Role, RolePermission, User, UserSession
from app.schemas.auth import AdminLoginRequest, AdminMeOut, TOTPSetupOut, TOTPVerifyRequest

router = APIRouter(prefix="/admin/auth", tags=["admin-auth"])


@router.post("/login", response_model=AdminMeOut, dependencies=[Depends(require_csrf)])
def admin_login(
    payload: AdminLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AdminMeOut:
    """Authenticate admin or staff account with strict rate limiting and optional TOTP."""
    ip = get_client_ip(request)
    email_digest = hash_lookup_key(payload.email, purpose="email")
    rate_limiter.check("admin_login_ip", ip, max_requests=10, window_seconds=300)
    rate_limiter.check("admin_login_acct", f"{ip}:{email_digest[:16]}", max_requests=5, window_seconds=300)

    user = db.execute(
        select(User).where(User.email_hash == email_digest, User.user_type == "admin")
    ).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        write_audit_log(
            db,
            action="admin.login_failed",
            resource_type="admin_auth",
            details={"email_hash": email_digest[:16]},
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
        display_name=principal.admin_user.display_name,
        role=principal.role_name,
        permissions=sorted(principal.permissions),
        totp_enabled=principal.admin_user.totp_enabled,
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

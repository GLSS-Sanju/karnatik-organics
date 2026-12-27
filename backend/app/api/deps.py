"""FastAPI dependencies for authentication, CSRF verification, RBAC, and audit logging."""

from dataclasses import dataclass
import ipaddress
import os
from typing import Any, Callable, Dict, Optional, Set
from urllib.parse import urlparse

from fastapi import Cookie, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.rate_limit import get_client_ip
from app.core.security import (
    ADMIN_SESSION_COOKIE,
    CSRF_COOKIE,
    CUSTOMER_SESSION_COOKIE,
    constant_time_equals,
    generate_opaque_token,
    hash_token,
)
from app.models.operations import AuditLog
from app.models.user import AdminUser, Role, RolePermission, User, UserSession


@dataclass
class AdminPrincipal:
    """Authenticated administrator context with resolved RBAC permissions."""

    user: User
    admin_user: AdminUser
    role_name: str
    permissions: Set[str]
    session: UserSession


def set_session_cookie(
    response: Response,
    cookie_name: str,
    raw_token: str,
    max_age_seconds: int,
    same_site: str = "lax",
) -> None:
    """Issue a hardened HttpOnly session cookie."""
    settings = get_settings()
    response.set_cookie(
        key=cookie_name,
        value=raw_token,
        max_age=max_age_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=same_site,
        path="/",
    )


def issue_csrf_cookie(response: Response, token: Optional[str] = None) -> str:
    """Issue or refresh the double-submit CSRF cookie readable by same-origin JS."""
    settings = get_settings()
    csrf_value = token or generate_opaque_token(24)
    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_value,
        max_age=7 * 24 * 3600,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return csrf_value


def clear_auth_cookies(response: Response, cookie_name: str) -> None:
    """Delete an authentication session cookie cleanly."""
    settings = get_settings()
    response.delete_cookie(
        key=cookie_name,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
    )


def _is_trusted_origin(origin_header: str, request: Optional[Request] = None) -> bool:
    settings = get_settings()
    parsed = urlparse(origin_header)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    origin_norm = f"{parsed.scheme}://{parsed.netloc}".lower()
    allowed = {o.lower() for o in settings.cors_origins_list}
    allowed.add(settings.public_base_url.rstrip("/").lower())
    for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        env_host = os.getenv(env_key, "").strip().rstrip("/").lower()
        if env_host:
            if env_host.startswith(("http://", "https://")):
                allowed.add(env_host)
            else:
                allowed.add(f"https://{env_host}")
    if origin_norm in allowed:
        return True
    if request is not None:
        is_vercel = os.getenv("VERCEL") == "1"
        candidate_hosts = []
        raw_host = (request.headers.get("host") or "").strip().lower()
        if raw_host:
            candidate_hosts.append(raw_host)
        if is_vercel:
            fwd_host = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip().lower()
            if fwd_host:
                candidate_hosts.append(fwd_host)
        candidate_schemes = {request.url.scheme.lower()}
        if is_vercel:
            fwd_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
            if fwd_proto in ("http", "https"):
                candidate_schemes.add(fwd_proto)
        for host in candidate_hosts:
            for scheme in candidate_schemes:
                if origin_norm == f"{scheme}://{host}":
                    return True
    if not settings.is_production:
        host = (parsed.hostname or "").lower()
        if host in {"localhost", "testserver"}:
            return True
        try:
            ip = ipaddress.ip_address(host)
            if not ip.is_link_local and (ip.is_loopback or ip.is_private):
                return True
        except ValueError:
            pass
    return False


def require_csrf(
    request: Request,
    csrf_cookie: Optional[str] = Cookie(default=None, alias=CSRF_COOKIE),
    x_csrf_token: Optional[str] = Header(default=None, alias="X-CSRF-Token"),
) -> None:
    """Enforce double-submit CSRF validation and Origin checking on state-changing requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    origin = request.headers.get("origin") or request.headers.get("referer")
    if origin and not _is_trusted_origin(origin, request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Untrusted request origin.",
        )

    if not csrf_cookie or not x_csrf_token or not constant_time_equals(csrf_cookie, x_csrf_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF verification failed. Refresh the page and retry.",
        )


def _resolve_active_session(
    db: Session, raw_token: Optional[str], expected_scope: str
) -> Optional[UserSession]:
    if not raw_token:
        return None
    digest = hash_token(raw_token)
    stmt = (
        select(UserSession)
        .options(joinedload(UserSession.user))
        .where(
            UserSession.token_hash == digest,
            UserSession.session_scope == expected_scope,
            UserSession.revoked_at.is_(None),
        )
    )
    session = db.execute(stmt).scalar_one_or_none()
    if not session:
        return None
    now = utcnow()
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        from datetime import timezone

        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        return None
    if not session.user or not session.user.is_active:
        return None
    return session


def get_current_customer(
    db: Session = Depends(get_db),
    raw_token: Optional[str] = Cookie(default=None, alias=CUSTOMER_SESSION_COOKIE),
) -> User:
    """Authenticate active customer from HttpOnly customer session cookie."""
    session = _resolve_active_session(db, raw_token, "customer")
    if not session or session.user.user_type != "customer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Customer authentication required.",
        )
    return session.user


def get_optional_customer(
    db: Session = Depends(get_db),
    raw_token: Optional[str] = Cookie(default=None, alias=CUSTOMER_SESSION_COOKIE),
) -> Optional[User]:
    """Return customer user if authenticated, otherwise None."""
    session = _resolve_active_session(db, raw_token, "customer")
    if not session or session.user.user_type != "customer":
        return None
    return session.user


SUPER_ADMIN_ONLY_PERMISSIONS: Set[str] = {
    "admins.manage",
    "data.reset",
    "investments.manage",
    "delivery.otp_override",
}


def resolve_admin_permissions(admin_user: AdminUser) -> Set[str]:
    """Resolve effective RBAC permissions for an admin account.

    - super_admin always keeps all role permissions (never locked out).
    - Other roles use admin_user.custom_permissions when explicitly configured
      by a super_admin (excluding super_admin-only capabilities), otherwise fall
      back to their role's default permissions.
    """
    role_name = admin_user.role.name if admin_user.role else ""
    role_perms = {rp.permission.code for rp in admin_user.role.role_permissions} if admin_user.role else set()
    if role_name == "super_admin":
        return role_perms
    if admin_user.custom_permissions is not None:
        return {
            str(code)
            for code in admin_user.custom_permissions
            if isinstance(code, str) and code not in SUPER_ADMIN_ONLY_PERMISSIONS
        }
    return role_perms


def get_current_admin(
    db: Session = Depends(get_db),
    raw_token: Optional[str] = Cookie(default=None, alias=ADMIN_SESSION_COOKIE),
) -> AdminPrincipal:
    """Authenticate administrator or staff account from isolated admin cookie."""
    session = _resolve_active_session(db, raw_token, "admin")
    if not session or session.user.user_type != "admin":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator authentication required.",
        )

    admin_stmt = (
        select(AdminUser)
        .options(
            joinedload(AdminUser.role)
            .joinedload(Role.role_permissions)
            .joinedload(RolePermission.permission)
        )
        .where(AdminUser.user_id == session.user.id)
    )
    admin_user = db.execute(admin_stmt).unique().scalar_one_or_none()
    if not admin_user or not admin_user.role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator profile is missing or disabled.",
        )

    perms = resolve_admin_permissions(admin_user)
    return AdminPrincipal(
        user=session.user,
        admin_user=admin_user,
        role_name=admin_user.role.name,
        permissions=perms,
        session=session,
    )


def require_permission(permission_code: str) -> Callable[[AdminPrincipal], AdminPrincipal]:
    """Build FastAPI dependency enforcing mandatory admin 2FA (when enabled) and RBAC permission."""

    def _checker(principal: AdminPrincipal = Depends(get_current_admin)) -> AdminPrincipal:
        if get_settings().admin_2fa_enforced and not principal.admin_user.totp_enabled:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="TOTP 2FA enrollment is required before accessing admin operations. Enable it in /admin/settings.",
            )
        if permission_code not in principal.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return principal

    return _checker


def write_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_user_id: Any = None,
    actor_role: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    request: Optional[Request] = None,
) -> None:
    """Append an immutable audit log entry inside the current DB session."""
    ip_address = get_client_ip(request) if request else None
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)

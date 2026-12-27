"""Customer authentication, registration, session management, and password reset."""

from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import (
    clear_auth_cookies,
    get_current_customer,
    get_optional_customer,
    issue_csrf_cookie,
    require_csrf,
    resolve_admin_permissions,
    set_session_cookie,
    write_audit_log,
)
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.email import send_email_if_configured
from app.core.rate_limit import get_client_ip, rate_limiter
from app.core.security import (
    ADMIN_SESSION_COOKIE,
    CSRF_COOKIE,
    CUSTOMER_SESSION_COOKIE,
    generate_opaque_token,
    hash_lookup_key,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)
from app.models.user import (
    AdminUser,
    CustomerProfile,
    PasswordResetToken,
    Role,
    RolePermission,
    User,
    UserSession,
)
from app.schemas.auth import (
    AdminMeOut,
    ChangePasswordRequest,
    CustomerMeOut,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)

router = APIRouter(prefix="/auth", tags=["customer-auth"])


@router.get("/csrf")
def get_csrf_token(response: Response) -> dict:
    """Issue a fresh CSRF cookie and echo token value for SPA headers."""
    token = issue_csrf_cookie(response)
    return {"csrf_token": token}


@router.get("/session")
def get_customer_session_status(
    customer: Optional[User] = Depends(get_optional_customer),
    db: Session = Depends(get_db),
) -> dict:
    """Non-401 SPA bootstrap check returning authenticated status and safe user profile."""
    if not customer:
        return {"authenticated": False, "user": None}
    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == customer.id)
    ).scalar_one_or_none()
    if not profile:
        return {"authenticated": False, "user": None}
    return {
        "authenticated": True,
        "user": CustomerMeOut(
            id=customer.id,
            email=customer.email,
            full_name=profile.full_name,
            mobile_number=profile.mobile_number,
            is_active=customer.is_active,
            created_at=customer.created_at,
        ).model_dump(mode="json"),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_csrf)])
def register_customer(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> CustomerMeOut:
    """Register a new customer with strong password validation and Argon2id hashing."""
    ip = get_client_ip(request)
    rate_limiter.check("customer_register", ip, max_requests=10, window_seconds=300)

    pw_error = validate_password_strength(payload.password, email=payload.email)
    if pw_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_error)

    email_digest = hash_lookup_key(payload.email, purpose="email")
    existing = db.execute(select(User).where(User.email_hash == email_digest)).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        email=payload.email,
        email_hash=email_digest,
        password_hash=hash_password(payload.password),
        user_type="customer",
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = CustomerProfile(
        user_id=user.id,
        full_name=payload.full_name,
        mobile_number=payload.mobile_number,
        terms_accepted_at=utcnow(),
    )
    db.add(profile)

    # Create immediate authenticated session after registration
    settings = get_settings()
    raw_session = generate_opaque_token(32)
    ttl_seconds = settings.session_customer_hours * 3600
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(raw_session),
            session_scope="customer",
            remember_me=False,
            ip_address=ip,
            user_agent=(request.headers.get("user-agent") or "")[:500],
            expires_at=utcnow() + timedelta(seconds=ttl_seconds),
        )
    )
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    set_session_cookie(response, CUSTOMER_SESSION_COOKIE, raw_session, ttl_seconds, same_site="lax")
    issue_csrf_cookie(response, token=request.cookies.get(CSRF_COOKIE))

    return CustomerMeOut(
        id=user.id,
        email=user.email,
        full_name=profile.full_name,
        username=profile.username,
        mobile_number=profile.mobile_number,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/login", dependencies=[Depends(require_csrf)])
def login_customer(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict:
    """Unified login by email or username for customers and administrators.

    Preserves strict session isolation: admin accounts receive an admin-scoped
    HttpOnly SameSite=Strict cookie; customer accounts receive a customer-scoped
    HttpOnly SameSite=Lax cookie.
    """
    ip = get_client_ip(request)
    identifier = payload.email.strip().lower()
    is_email = "@" in identifier
    ident_digest = hash_lookup_key(identifier, purpose="email" if is_email else "customer_username")
    admin_uname_digest = None if is_email else hash_lookup_key(identifier, purpose="admin_username")
    acct_rate_key = f"{ip}:{(admin_uname_digest or ident_digest)[:16]}"
    rate_limiter.check("customer_login_ip", ip, max_requests=20, window_seconds=300)
    rate_limiter.check("customer_login_acct", acct_rate_key, max_requests=6, window_seconds=300)

    user: Optional[User] = None
    if is_email:
        user = db.execute(select(User).where(User.email_hash == ident_digest)).scalar_one_or_none()
    else:
        matched_profile = db.execute(
            select(CustomerProfile).where(CustomerProfile.username_hash == ident_digest)
        ).scalar_one_or_none()
        if matched_profile:
            user = db.execute(
                select(User).where(User.id == matched_profile.user_id, User.user_type == "customer")
            ).scalar_one_or_none()
        if not user and admin_uname_digest:
            matched_admin = db.execute(
                select(AdminUser).where(AdminUser.username_hash == admin_uname_digest)
            ).scalar_one_or_none()
            if matched_admin:
                user = db.execute(
                    select(User).where(User.id == matched_admin.user_id, User.user_type == "admin")
                ).scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        if user and user.user_type == "admin":
            write_audit_log(
                db,
                action="admin.login_failed",
                resource_type="admin_auth",
                details={"ident_hash": (admin_uname_digest or ident_digest)[:16]},
                request=request,
            )
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is currently suspended. Please contact support.",
        )

    settings = get_settings()
    now = utcnow()

    if user.user_type == "admin":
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

        ttl_seconds = settings.session_admin_hours * 3600
        raw_session = generate_opaque_token(32)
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

        clear_auth_cookies(response, CUSTOMER_SESSION_COOKIE)
        set_session_cookie(response, ADMIN_SESSION_COOKIE, raw_session, ttl_seconds, same_site="strict")
        issue_csrf_cookie(response, token=request.cookies.get(CSRF_COOKIE))

        perms = sorted(resolve_admin_permissions(admin_user))
        admin_out = AdminMeOut(
            id=user.id,
            email=user.email,
            username=admin_user.username,
            display_name=admin_user.display_name,
            role=admin_user.role.name,
            permissions=perms,
            totp_enabled=admin_user.totp_enabled,
        ).model_dump(mode="json")
        return {
            "account_type": "admin",
            "redirect_to": "/admin/dashboard",
            "admin": admin_out,
        }

    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == user.id)
    ).scalar_one_or_none()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer profile incomplete.",
        )

    ttl_seconds = (
        settings.session_customer_remember_days * 86400
        if payload.remember_me
        else settings.session_customer_hours * 3600
    )
    raw_session = generate_opaque_token(32)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(raw_session),
            session_scope="customer",
            remember_me=payload.remember_me,
            ip_address=ip,
            user_agent=(request.headers.get("user-agent") or "")[:500],
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
    )
    db.commit()

    clear_auth_cookies(response, ADMIN_SESSION_COOKIE)
    set_session_cookie(response, CUSTOMER_SESSION_COOKIE, raw_session, ttl_seconds, same_site="lax")
    issue_csrf_cookie(response, token=request.cookies.get(CSRF_COOKIE))

    customer_out = CustomerMeOut(
        id=user.id,
        email=user.email,
        full_name=profile.full_name,
        username=profile.username,
        mobile_number=profile.mobile_number,
        is_active=user.is_active,
        created_at=user.created_at,
    ).model_dump(mode="json")
    return {
        **customer_out,
        "account_type": "customer",
        "redirect_to": "/account",
    }


@router.post("/logout", dependencies=[Depends(require_csrf)])
def logout_customer(
    response: Response,
    db: Session = Depends(get_db),
    raw_token: Optional[str] = Cookie(default=None, alias=CUSTOMER_SESSION_COOKIE),
) -> dict:
    """Revoke current customer session on the server and clear session cookie."""
    if raw_token:
        session = db.execute(
            select(UserSession).where(
                UserSession.token_hash == hash_token(raw_token),
                UserSession.session_scope == "customer",
                UserSession.revoked_at.is_(None),
            )
        ).scalar_one_or_none()
        if session:
            session.revoked_at = utcnow()
            db.commit()

    clear_auth_cookies(response, CUSTOMER_SESSION_COOKIE)
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=CustomerMeOut)
def get_customer_me(
    customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CustomerMeOut:
    """Return authenticated customer's safe profile (never exposes password hash)."""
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


@router.post("/forgot-password", dependencies=[Depends(require_csrf)])
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Generate a single-use 15-minute reset token without revealing email existence."""
    ip = get_client_ip(request)
    rate_limiter.check("forgot_password", ip, max_requests=5, window_seconds=300)

    settings = get_settings()
    email_digest = hash_lookup_key(payload.email, purpose="email")
    user = db.execute(
        select(User).where(
            User.email_hash == email_digest,
            User.user_type == "customer",
            User.is_active.is_(True),
        )
    ).scalar_one_or_none()

    if user:
        raw_token = generate_opaque_token(32)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=utcnow() + timedelta(minutes=settings.password_reset_minutes),
            )
        )
        db.commit()

        reset_link = f"{settings.public_base_url.rstrip('/')}/reset-password?token={raw_token}"
        send_email_if_configured(
            to_email=user.email,
            subject="Karnatik Organics — Password Reset Instructions",
            body_text=(
                "You requested a password reset for your Karnatik Organics account.\n\n"
                f"Reset link (valid for {settings.password_reset_minutes} minutes, single use):\n"
                f"{reset_link}\n\n"
                "If you did not request this change, you may ignore this email."
            ),
        )

    return {
        "message": "If an account is registered with that email address, password reset instructions have been processed.",
        "smtp_configured": settings.smtp_configured,
    }


@router.post("/reset-password", dependencies=[Depends(require_csrf)])
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Validate single-use reset token, set new strong password, and revoke active sessions."""
    ip = get_client_ip(request)
    rate_limiter.check("reset_password", ip, max_requests=8, window_seconds=300)

    digest = hash_token(payload.token)
    reset_row = db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == digest)
    ).scalar_one_or_none()

    now = utcnow()
    if not reset_row or reset_row.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid or has already been used.",
        )

    expires_at = reset_row.expires_at
    if expires_at.tzinfo is None:
        from datetime import timezone

        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link has expired. Please request a new one.",
        )

    user = db.execute(select(User).where(User.id == reset_row.user_id)).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid.",
        )

    pw_error = validate_password_strength(payload.new_password, email=user.email)
    if pw_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_error)

    user.password_hash = hash_password(payload.new_password)
    user.updated_at = now
    reset_row.used_at = now

    # Revoke all existing sessions for security
    for sess in db.execute(
        select(UserSession).where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
        )
    ).scalars():
        sess.revoked_at = now

    db.commit()
    return {"message": "Password reset successfully. You may now sign in with your new password."}


@router.post("/change-password", dependencies=[Depends(require_csrf)])
def change_password(
    payload: ChangePasswordRequest,
    customer: User = Depends(get_current_customer),
    raw_token: Optional[str] = Cookie(default=None, alias=CUSTOMER_SESSION_COOKIE),
    db: Session = Depends(get_db),
) -> dict:
    """Change password for an authenticated customer and revoke other active sessions."""
    if not verify_password(payload.current_password, customer.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    pw_error = validate_password_strength(payload.new_password, email=customer.email)
    if pw_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_error)

    now = utcnow()
    customer.password_hash = hash_password(payload.new_password)
    customer.updated_at = now

    current_hash = hash_token(raw_token) if raw_token else ""
    for sess in db.execute(
        select(UserSession).where(
            UserSession.user_id == customer.id,
            UserSession.revoked_at.is_(None),
        )
    ).scalars():
        if sess.token_hash != current_hash:
            sess.revoked_at = now

    db.commit()
    return {"message": "Password updated successfully."}

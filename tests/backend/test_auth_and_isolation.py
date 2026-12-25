"""Authentication, password hashing, password reset, CSRF, and IDOR isolation tests."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.database import get_session_factory, utcnow
from app.core.security import decrypt_pii, generate_opaque_token, hash_lookup_key, hash_token, verify_password
from app.models.user import PasswordResetToken, User
from app.seed import INITIAL_PRODUCTS


def _register_customer(tc: TestClient, email: str, name: str = "Asha Rao", mobile: str = "9876543210"):
    return tc.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "mobile_number": mobile,
            "password": "StrongUser@2026",
            "confirm_password": "StrongUser@2026",
            "terms_accepted": True,
        },
    )


def test_customer_registration_duplicate_prevention_and_argon2_hashing(client: TestClient):
    res = _register_customer(client, "asha@example.com")
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "asha@example.com"
    assert "password" not in body
    assert "password_hash" not in body

    # Duplicate email rejected
    dup = _register_customer(client, "asha@example.com")
    assert dup.status_code == 409

    # Verify Argon2id(HMAC-SHA512) password hash + HMAC-SHA512 email_hash + Fernet PII protection in raw DB
    db = get_session_factory()()
    try:
        cust_hash = hash_lookup_key("asha@example.com", purpose="email")
        user = db.execute(select(User).where(User.email_hash == cust_hash)).scalar_one()
        assert user.password_hash.startswith("$argon2id$")
        assert verify_password("StrongUser@2026", user.password_hash)

        raw_user = db.execute(
            text("SELECT email, email_hash, password_hash FROM users WHERE id = :uid"),
            {"uid": str(user.id).replace("-", "") if len(str(user.id)) == 36 and db.bind.dialect.name == "sqlite" else user.id},
        ).first()
        assert raw_user is not None
        raw_email, raw_email_hash, raw_pw = raw_user
        assert raw_email.startswith("enc:v1:")
        assert "asha@example.com" not in raw_email
        assert raw_email_hash == cust_hash and len(raw_email_hash) == 128
        assert raw_pw.startswith("$argon2id$")

        raw_profile = db.execute(
            text("SELECT full_name, mobile_number, mobile_hash FROM customer_profiles WHERE user_id = :uid"),
            {"uid": str(user.id).replace("-", "") if db.bind.dialect.name == "sqlite" else user.id},
        ).first()
        assert raw_profile is not None
        raw_name, raw_mobile, raw_mobile_hash = raw_profile
        assert raw_name.startswith("enc:v1:") and "Asha Rao" not in raw_name
        assert raw_mobile.startswith("enc:v1:") and "9876543210" not in raw_mobile
        assert raw_mobile_hash == hash_lookup_key("9876543210", purpose="mobile")

        # Admin credentials also stored as HMAC-SHA256 email_hash + Fernet email + Argon2id password_hash
        admin_hash = hash_lookup_key("owner@karnatik.test", purpose="email")
        raw_admin = db.execute(
            text("SELECT email, email_hash, password_hash FROM users WHERE email_hash = :eh"),
            {"eh": admin_hash},
        ).first()
        assert raw_admin is not None
        assert raw_admin[0].startswith("enc:v1:") and "owner@karnatik.test" not in raw_admin[0]
        assert raw_admin[2].startswith("$argon2id$")
        assert decrypt_pii("legacy@example.com") == "legacy@example.com"
    finally:
        db.close()


def test_weak_password_rejected_on_registration(client: TestClient):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Weak Test",
            "email": "weak@example.com",
            "mobile_number": "9876543211",
            "password": "password",
            "confirm_password": "password",
            "terms_accepted": True,
        },
    )
    assert res.status_code == 422


def test_login_invalid_credentials_and_logout(client: TestClient):
    _register_customer(client, "loginuser@example.com")
    assert client.post("/api/v1/auth/logout").status_code == 200

    # Protected endpoint blocked after logout
    assert client.get("/api/v1/auth/me").status_code == 401

    # Invalid password rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "loginuser@example.com", "password": "WrongPassword!99", "remember_me": True},
    )
    assert bad.status_code == 401

    # Valid login with Remember Me succeeds
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "loginuser@example.com", "password": "StrongUser@2026", "remember_me": True},
    )
    assert ok.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_csrf_required_on_mutations(test_env):
    from app.api.deps import _is_trusted_origin
    from app.main import create_app

    # Dev allows localhost / LAN dev origins while still rejecting external origins
    assert _is_trusted_origin("http://localhost:5173") is True
    assert _is_trusted_origin("http://10.92.74.200:5173") is True
    assert _is_trusted_origin("http://[::1]:5173") is True
    assert _is_trusted_origin("https://evil.example") is False

    app = create_app()
    with TestClient(app) as tc:
        # Missing X-CSRF-Token header & cookie rejected with 403
        res = tc.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "StrongUser@2026"},
        )
        assert res.status_code == 403

        # Untrusted Origin rejected even with matching CSRF cookie & header
        csrf_token = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
        bad_origin = tc.post(
            "/api/v1/auth/login",
            headers={"X-CSRF-Token": csrf_token, "Origin": "https://evil.example"},
            json={"email": "nobody@example.com", "password": "StrongUser@2026"},
        )
        assert bad_origin.status_code == 403
        assert bad_origin.json()["error"]["message"] == "Untrusted request origin."

        # Spoofed X-Forwarded-Host outside Vercel is still rejected
        spoofed = tc.post(
            "/api/v1/auth/login",
            headers={
                "X-CSRF-Token": csrf_token,
                "Origin": "https://evil.example",
                "X-Forwarded-Host": "evil.example",
                "X-Forwarded-Proto": "https",
            },
            json={"email": "nobody@example.com", "password": "StrongUser@2026"},
        )
        assert spoofed.status_code == 403
        assert spoofed.json()["error"]["message"] == "Untrusted request origin."


def test_vercel_same_origin_trusted_in_csrf(monkeypatch, test_env):
    from starlette.requests import Request
    from app.api.deps import _is_trusted_origin

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "karnatik-organics-s1ql.vercel.app")

    # Direct match via Vercel deployment URL env var
    assert _is_trusted_origin("https://karnatik-organics-s1ql.vercel.app") is True
    assert _is_trusted_origin("https://evil.example") is False

    # Same-origin preview deployment matching Vercel forwarded host/proto
    scope = {
        "type": "http",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/auth/login",
        "headers": [
            (b"host", b"internal.service"),
            (b"x-forwarded-host", b"karnatik-organics-preview.vercel.app"),
            (b"x-forwarded-proto", b"https"),
        ],
    }
    req = Request(scope)
    assert _is_trusted_origin("https://karnatik-organics-preview.vercel.app", req) is True
    assert _is_trusted_origin("https://evil.example", req) is False


def test_password_reset_single_use_and_non_enumerating(client: TestClient):
    _register_customer(client, "resetme@example.com")
    client.post("/api/v1/auth/logout")

    # Non-existent email returns identical 200 message
    r_missing = client.post("/api/v1/auth/forgot-password", json={"email": "nonexistent@example.com"})
    r_real = client.post("/api/v1/auth/forgot-password", json={"email": "resetme@example.com"})
    assert r_missing.status_code == 200
    assert r_real.status_code == 200
    assert r_missing.json()["message"] == r_real.json()["message"]

    # Insert known reset token hash to simulate clicking emailed link
    raw_token = generate_opaque_token(32)
    db = get_session_factory()()
    try:
        user = db.execute(
            select(User).where(User.email_hash == hash_lookup_key("resetme@example.com", purpose="email"))
        ).scalar_one()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=utcnow() + timedelta(minutes=15),
            )
        )
        db.commit()
    finally:
        db.close()

    # Use token once
    reset_ok = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "NewStrongPass#2026",
            "confirm_password": "NewStrongPass#2026",
        },
    )
    assert reset_ok.status_code == 200

    # Reusing same token fails
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "AnotherPass#2026",
            "confirm_password": "AnotherPass#2026",
        },
    )
    assert reuse.status_code == 400

    # New password works for login
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@example.com", "password": "NewStrongPass#2026"},
    )
    assert login.status_code == 200

    # Expired reset token rejected
    expired_raw = generate_opaque_token(32)
    db = get_session_factory()()
    try:
        user = db.execute(
            select(User).where(User.email_hash == hash_lookup_key("resetme@example.com", purpose="email"))
        ).scalar_one()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(expired_raw),
                expires_at=utcnow() - timedelta(minutes=1),
            )
        )
        db.commit()
    finally:
        db.close()

    expired_res = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": expired_raw,
            "new_password": "ExpiredPass#2026",
            "confirm_password": "ExpiredPass#2026",
        },
    )
    assert expired_res.status_code == 400


def test_customer_data_isolation_prevents_idor(test_env):
    from app.main import create_app

    app = create_app()
    with TestClient(app) as tc_a, TestClient(app) as tc_b:
        for tc in (tc_a, tc_b):
            csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
            tc.headers.update({"X-CSRF-Token": csrf})

        assert _register_customer(tc_a, "cust_a@example.com", "Customer A").status_code == 201
        assert _register_customer(tc_b, "cust_b@example.com", "Customer B").status_code == 201

        # Customer A adds item and checks out
        products = tc_a.get("/api/v1/products").json()
        assert len(products) == len(INITIAL_PRODUCTS)
        prod_id = products[0]["id"]

        assert tc_a.post("/api/v1/cart/items", json={"product_id": prod_id, "quantity": 1}).status_code == 200
        addr_res = tc_a.post(
            "/api/v1/account/addresses",
            json={
                "recipient_name": "Customer A",
                "mobile_number": "9876543210",
                "address_line1": "12 MG Road",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560001",
                "is_default": True,
            },
        )
        assert addr_res.status_code == 201
        addr_id = addr_res.json()["id"]

        order_res = tc_a.post(
            "/api/v1/checkout",
            json={"address_id": addr_id, "payment_method": "cod"},
        )
        assert order_res.status_code == 201
        order_num = order_res.json()["order_number"]

        # Customer B cannot access Customer A's order, address, or cancel Customer A's order
        assert tc_b.get(f"/api/v1/orders/{order_num}").status_code == 404
        assert tc_b.post(f"/api/v1/orders/{order_num}/cancel", json={"reason": "hijack"}).status_code == 404
        assert tc_b.delete(f"/api/v1/account/addresses/{addr_id}").status_code == 404
        assert tc_b.get("/api/v1/orders").json() == []

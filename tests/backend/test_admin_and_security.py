"""Admin RBAC, TOTP 2FA, upload security, SQLi/XSS sanitization, and rate-limiting tests."""

import io

import pyotp
import pytest
from fastapi.testclient import TestClient
from PIL import Image


def _login_admin(tc: TestClient, email: str = "owner@karnatik.test", password: str = "KarnatikBoss!2026"):
    return tc.post("/api/v1/admin/auth/login", json={"email": email, "password": password})


def test_customer_cannot_access_admin_and_staff_rbac_enforced(test_env):
    from app.main import create_app

    app = create_app()
    with TestClient(app) as cust, TestClient(app) as staff:
        for tc in (cust, staff):
            csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
            tc.headers.update({"X-CSRF-Token": csrf})

        # Customer logged in
        cust.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Regular User",
                "email": "reg@example.com",
                "mobile_number": "9876543210",
                "password": "StrongUser@2026",
                "confirm_password": "StrongUser@2026",
                "terms_accepted": True,
            },
        )
        # Customer session rejected on admin routes
        assert cust.get("/api/v1/admin/dashboard").status_code == 401
        assert cust.get("/api/v1/admin/customers").status_code == 401

        # Staff user (order_staff) can read orders, cannot write products or change settings
        assert _login_admin(staff, "staff@karnatik.test", "KarnatikDesk!2026").status_code == 200
        assert staff.get("/api/v1/admin/orders").status_code == 200
        assert staff.get("/api/v1/admin/settings").status_code == 403
        assert (
            staff.post(
                "/api/v1/admin/categories",
                json={"name": "Unauthorized Category"},
            ).status_code
            == 403
        )


def test_admin_product_crud_and_secure_file_uploads(client: TestClient):
    assert _login_admin(client).status_code == 200

    cats = client.get("/api/v1/admin/categories").json()
    cat_id = cats[0]["id"]

    # Create product
    created = client.post(
        "/api/v1/admin/products",
        json={
            "category_id": cat_id,
            "sku": "KO-TEST-99",
            "name": "Sandalwood Test Bar",
            "short_description": "Verified test product description.",
            "description": "Full verified description for Sandalwood Test Bar.",
            "price_inr": 249.00,
            "weight_grams": 125,
            "ingredients": "Verified Coconut Oil, Sandalwood Powder",
            "benefits": "Gentle cleansing",
            "usage_instructions": "Lather with water.",
            "storage_instructions": "Dry soap tray.",
            "initial_stock": 12,
            "low_stock_threshold": 4,
            "is_active": True,
            "is_placeholder_data": False,
        },
    )
    assert created.status_code == 201
    prod_id = created.json()["id"]

    # Update price
    upd = client.patch(f"/api/v1/admin/products/{prod_id}", json={"price_inr": 265.00})
    assert upd.status_code == 200
    assert upd.json()["price_inr"] == "265.00"

    # Reject malicious SVG / script upload disguised as .jpg or .svg
    bad_svg = client.post(
        f"/api/v1/admin/products/{prod_id}/images",
        files={"file": ("evil.svg", b"<svg><script>alert(1)</script></svg>", "image/svg+xml")},
    )
    assert bad_svg.status_code == 400

    fake_jpg = client.post(
        f"/api/v1/admin/products/{prod_id}/images",
        files={"file": ("shell.jpg", b"<?php system($_GET['c']); ?>", "image/jpeg")},
    )
    assert fake_jpg.status_code == 400

    # Accept genuine PNG, re-encoded safely as .webp
    img_buf = io.BytesIO()
    Image.new("RGB", (120, 90), color=(35, 77, 50)).save(img_buf, format="PNG")
    img_buf.seek(0)
    good_up = client.post(
        f"/api/v1/admin/products/{prod_id}/images",
        files={"file": ("soap.png", img_buf.getvalue(), "image/png")},
        data={"alt_text": "Sandalwood soap photo", "is_primary": "true"},
    )
    assert good_up.status_code == 201
    file_path = good_up.json()["file_path"]
    assert file_path.startswith("/media/products/") and file_path.endswith(".webp")

    # Image serves cleanly with nosniff
    media = client.get(file_path)
    assert media.status_code == 200
    assert media.headers.get("x-content-type-options") == "nosniff"

    # Delete product cleans up
    assert client.delete(f"/api/v1/admin/products/{prod_id}").status_code == 200


def test_admin_totp_2fa_enrollment_and_verification(client: TestClient):
    assert _login_admin(client).status_code == 200
    setup = client.post("/api/v1/admin/auth/totp/setup").json()
    code = pyotp.TOTP(setup["secret"]).now()
    assert client.post("/api/v1/admin/auth/totp/verify", json={"code": code}).status_code == 200
    client.post("/api/v1/admin/auth/logout")

    # No-code check
    no_code = client.post(
        "/api/v1/admin/auth/login",
        json={"email": "owner@karnatik.test", "password": "KarnatikBoss!2026"},
    )
    assert no_code.status_code == 401

    # Login with valid code succeeds
    with_code = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "owner@karnatik.test",
            "password": "KarnatikBoss!2026",
            "totp_code": pyotp.TOTP(setup["secret"]).now(),
        },
    )
    assert with_code.status_code == 200


def test_sqli_xss_sanitization_and_rate_limiting(client: TestClient):
    # SQL injection attempt in search query returns normal safe empty list without DB errors
    sqli = client.get("/api/v1/products?search=%27%20OR%20%271%27=%271%27;--")
    assert sqli.status_code == 200
    assert sqli.json() == []

    # XSS HTML tags stripped on contact submission
    contact = client.post(
        "/api/v1/public/contact",
        json={
            "name": "<script>alert(1)</script>Ramesh",
            "email": "ramesh@example.com",
            "subject": "<b>Soap Question</b>",
            "message": "Hello <img src=x onerror=alert(1)> testing safety here.",
        },
    )
    assert contact.status_code == 201

    # Admin inspects contact message and verifies tags were stripped
    assert _login_admin(client).status_code == 200
    msgs = client.get("/api/v1/admin/contact-messages").json()
    assert "<script>" not in msgs[0]["name"]
    assert "<img" not in msgs[0]["message"]

    # Rate limit triggers 429 on repeated failed customer logins
    for _ in range(6):
        client.post(
            "/api/v1/auth/login",
            json={"email": "bruteforce@example.com", "password": "WrongPassword!1"},
        )
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "bruteforce@example.com", "password": "WrongPassword!1"},
    )
    assert blocked.status_code == 429


def test_inventory_adjustments_upi_verification_and_csv_sanitization(test_env):
    from app.main import create_app

    app = create_app()
    with TestClient(app) as adm, TestClient(app) as cust:
        for tc in (adm, cust):
            csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
            tc.headers.update({"X-CSRF-Token": csrf})

        assert _login_admin(adm).status_code == 200

        # Enable manual UPI in settings
        assert (
            adm.patch(
                "/api/v1/admin/settings",
                json={"upi_manual_enabled": True, "upi_vpa": "karnatik@upi"},
            ).status_code
            == 200
        )

        # Create product whose name starts with '=' to test CSV formula neutralization
        cats = adm.get("/api/v1/admin/categories").json()
        prod = adm.post(
            "/api/v1/admin/products",
            json={
                "category_id": cats[0]["id"],
                "sku": "KO-CSV-1",
                "name": "=CMD() Herbal Bar",
                "short_description": "Test formula neutralization.",
                "description": "Verified test formula neutralization bar.",
                "price_inr": 150.00,
                "weight_grams": 100,
                "ingredients": "Coconut oil",
                "benefits": "Cleansing",
                "usage_instructions": "Wash gently.",
                "storage_instructions": "Dry rack.",
                "initial_stock": 5,
                "low_stock_threshold": 3,
                "is_active": True,
                "is_placeholder_data": False,
            },
        ).json()

        # Negative adjustment below zero is rejected
        bad_adj = adm.post(
            f"/api/v1/admin/inventory/{prod['id']}/adjust",
            json={"quantity_delta": -10, "reason": "damage_writeoff", "note": "Broken"},
        )
        assert bad_adj.status_code == 400

        # Valid restock adjustment succeeds & logs ledger
        ok_adj = adm.post(
            f"/api/v1/admin/inventory/{prod['id']}/adjust",
            json={"quantity_delta": 5, "reason": "restock", "note": "Batch #2"},
        )
        assert ok_adj.status_code == 200
        assert ok_adj.json()["available_quantity"] == 10

        # Customer checks out with Manual UPI
        cust.post(
            "/api/v1/auth/register",
            json={
                "full_name": "UPI Buyer",
                "email": "upi@example.com",
                "mobile_number": "9876543288",
                "password": "StrongUser@2026",
                "confirm_password": "StrongUser@2026",
                "terms_accepted": True,
            },
        )
        cust.post("/api/v1/cart/items", json={"product_id": prod["id"], "quantity": 1})
        order = cust.post(
            "/api/v1/checkout",
            json={
                "new_address": {
                    "recipient_name": "UPI Buyer",
                    "mobile_number": "9876543288",
                    "address_line1": "10 Residency Road",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "postal_code": "560025",
                },
                "payment_method": "upi_manual",
                "upi_reference_id": "UTR4099887766",
            },
        ).json()
        assert order["payment_status"] == "verification_pending"

        # Admin verifies payment server-side
        verified = adm.patch(
            f"/api/v1/admin/orders/{order['id']}/payment",
            json={"payment_status": "paid", "reference_id": "UTR4099887766"},
        )
        assert verified.status_code == 200
        assert verified.json()["payment_status"] == "paid"

        # Product linked to an order cannot be hard-deleted
        assert adm.delete(f"/api/v1/admin/products/{prod['id']}").status_code == 409

        # Export CSV neutralizes leading '=' cell
        csv_text = adm.get("/api/v1/admin/reports/export?format=csv&period=daily").text
        assert "'=CMD() Herbal Bar" in csv_text


def test_production_config_security_headers_body_limit_and_totp_rate_limit(client: TestClient):
    from app.core.config import Settings

    # 1. Production validator rejects default/placeholder secrets and credentials
    with pytest.raises(ValueError):
        Settings(
            app_env="production",
            secret_key="dev-insecure-default",
            database_url="mysql+pymysql://u:StrongPass123@127.0.0.1:3306/ko",
        )

    with pytest.raises(ValueError):
        Settings(
            app_env="production",
            secret_key="prod-secret-key-at-least-thirty-two-bytes-long",
            database_url="mysql+pymysql://u:change_me@127.0.0.1:3306/ko",
        )

    # 2. CSP & hardening headers on API responses
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert "default-src 'self'" in health.headers.get("content-security-policy", "")

    # 3. Request size limit rejects > 1 MB JSON payload cleanly with 413
    oversized = client.post(
        "/api/v1/public/contact",
        content=b"{" + b" " * (1_048_580) + b"}",
        headers={"Content-Type": "application/json"},
    )
    assert oversized.status_code == 413

    # 4. Strict Google Maps embed URL validation & TOTP operation rate limit
    assert _login_admin(client).status_code == 200
    bad_maps = client.patch(
        "/api/v1/admin/settings",
        json={"google_maps_embed_url": "https://evil.example/maps?q=x"},
    )
    assert bad_maps.status_code == 422

    ok_maps = client.patch(
        "/api/v1/admin/settings",
        json={"google_maps_embed_url": "https://www.google.com/maps/embed?pb=demo"},
    )
    assert ok_maps.status_code == 200

    assert client.post("/api/v1/admin/auth/totp/setup").status_code == 200
    statuses = [
        client.post("/api/v1/admin/auth/totp/verify", json={"code": "000000"}).status_code
        for _ in range(7)
    ]
    assert 429 in statuses


def test_product_filters_pagination_review_moderation_and_extended_exports(test_env):
    from app.main import create_app

    app = create_app()
    with TestClient(app) as cust, TestClient(app) as adm, TestClient(app) as staff:
        for tc in (cust, adm, staff):
            csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
            tc.headers.update({"X-CSRF-Token": csrf})

        # 1. Product price range, invalid range, and pagination headers
        bad_range = cust.get("/api/v1/products?min_price=500&max_price=100")
        assert bad_range.status_code == 400

        ranged = cust.get("/api/v1/products?min_price=200&max_price=220")
        assert ranged.status_code == 200
        assert all(200 <= float(p["price_inr"]) <= 220 for p in ranged.json())

        paged = cust.get("/api/v1/products?page=1&page_size=2")
        assert paged.status_code == 200
        assert len(paged.json()) == 2
        assert paged.headers.get("x-total-count") == "5"
        assert paged.headers.get("x-total-pages") == "3"

        # 2. Customer registers (formula-prefixed name), submits review
        assert (
            cust.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "=EVIL_NAME",
                    "email": "review_tester@example.com",
                    "mobile_number": "9876543299",
                    "password": "StrongUser@2026",
                    "confirm_password": "StrongUser@2026",
                    "terms_accepted": True,
                },
            ).status_code
            == 201
        )
        rev_res = cust.post(
            "/api/v1/products/coconut-radiance/reviews",
            json={"rating": 5, "title": "Gentle soap", "comment": "Very soothing daily wash."},
        )
        assert rev_res.status_code == 201
        rev_id = rev_res.json()["id"]

        # 3. Admin moderates review + verifies audit log
        assert _login_admin(adm).status_code == 200
        all_revs = adm.get("/api/v1/admin/reviews")
        assert all_revs.status_code == 200
        assert any(r["id"] == rev_id for r in all_revs.json())

        hide_res = adm.patch(f"/api/v1/admin/reviews/{rev_id}", json={"is_approved": False})
        assert hide_res.status_code == 200
        assert cust.get("/api/v1/products/coconut-radiance").json()["review_count"] == 0

        show_res = adm.patch(f"/api/v1/admin/reviews/{rev_id}", json={"is_approved": True})
        assert show_res.status_code == 200
        assert cust.get("/api/v1/products/coconut-radiance").json()["review_count"] == 1

        logs = adm.get("/api/v1/admin/audit-logs?limit=20").json()
        assert any(entry["action"] == "review.moderate" for entry in logs)

        # 4. Extended Order & Customer CSV/XLSX exports + RBAC enforcement
        cust_csv = adm.get("/api/v1/admin/reports/export?report_type=customers&format=csv")
        assert cust_csv.status_code == 200
        assert "'=EVIL_NAME" in cust_csv.text
        assert "$argon2" not in cust_csv.text

        ord_xlsx = adm.get("/api/v1/admin/reports/export?report_type=orders&format=xlsx")
        assert ord_xlsx.status_code == 200
        assert len(ord_xlsx.content) > 100

        assert _login_admin(staff, "staff@karnatik.test", "KarnatikDesk!2026").status_code == 200
        assert staff.get("/api/v1/admin/orders").status_code == 200
        assert (
            staff.get("/api/v1/admin/reports/export?report_type=orders&format=csv").status_code
            == 403
        )
        assert (
            staff.get("/api/v1/admin/reports/export?report_type=customers&format=csv").status_code
            == 403
        )
        assert staff.get("/api/v1/admin/audit-logs").status_code == 403


def test_rate_limiter_ignores_spoofed_forwarded_for_left_hops():
    from types import SimpleNamespace

    from app.core.rate_limit import get_client_ip

    req_xff = SimpleNamespace(
        client=SimpleNamespace(host="127.0.0.1"),
        headers={"x-forwarded-for": "9.9.9.9, 198.51.100.42"},
    )
    assert get_client_ip(req_xff) == "198.51.100.42"

    req_real_ip = SimpleNamespace(
        client=SimpleNamespace(host="127.0.0.1"),
        headers={
            "x-real-ip": "203.0.113.10",
            "x-forwarded-for": "9.9.9.9, 198.51.100.42",
        },
    )
    assert get_client_ip(req_real_ip) == "203.0.113.10"

    req_direct_spoof = SimpleNamespace(
        client=SimpleNamespace(host="198.51.100.77"),
        headers={"x-forwarded-for": "1.2.3.4"},
    )
    assert get_client_ip(req_direct_spoof) == "198.51.100.77"




"""Comprehensive tests for Phase 2–5: username, Our Story, cart GST, mocked Razorpay, mocked Shiprocket, security & red theme."""

import json
from decimal import Decimal

from app.core.config import get_settings
from app.main import create_app
from app.services.razorpay_service import compute_webhook_signature
from tests.backend.conftest import get_new_client


def _register_customer(app, email: str, name: str, mobile: str, password: str = "SafePass!2026"):
    c = get_new_client(app)
    res = c.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "mobile_number": mobile,
            "password": password,
            "confirm_password": password,
            "terms_accepted": True,
        },
    )
    assert res.status_code == 201, res.text
    return c


def _login_admin(app, email: str = "owner@karnatik.test", password: str = "KarnatikBoss!2026"):
    c = get_new_client(app)
    res = c.post("/api/v1/admin/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return c


def _place_gateway_order(cust, products):
    p = products[0]
    assert cust.post("/api/v1/cart/items", json={"product_id": p["id"], "quantity": 2}).status_code == 200
    res = cust.post(
        "/api/v1/checkout",
        json={
            "new_address": {
                "recipient_name": "Test Buyer",
                "mobile_number": "9876500001",
                "address_line1": "123 MG Road Basavana Ganguru",
                "city": "Shivamogga",
                "state": "Karnataka",
                "postal_code": "577204",
                "is_default": True,
            },
            "save_new_address": True,
            "payment_method": "gateway",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_customer_username_change_duplicate_block_and_login_by_username(test_env):
    app = create_app()
    c1 = _register_customer(app, "user1@example.com", "Priya One", "9876501111")
    c2 = _register_customer(app, "user2@example.com", "Priya Two", "9876502222")

    # Invalid username rejected
    bad = c1.patch(
        "/api/v1/account/profile",
        json={"full_name": "Priya One", "mobile_number": "9876501111", "username": "a!"},
    )
    assert bad.status_code == 422

    # Valid username saved
    ok = c1.patch(
        "/api/v1/account/profile",
        json={"full_name": "Priya One", "mobile_number": "9876501111", "username": "priya_k"},
    )
    assert ok.status_code == 200
    assert ok.json()["username"] == "priya_k"

    # Duplicate username blocked
    dup = c2.patch(
        "/api/v1/account/profile",
        json={"full_name": "Priya Two", "mobile_number": "9876502222", "username": "priya_k"},
    )
    assert dup.status_code == 409

    # Customer can log in using username instead of email
    c_login = get_new_client(app)
    lr = c_login.post("/api/v1/auth/login", json={"email": "priya_k", "password": "SafePass!2026"})
    assert lr.status_code == 200
    assert lr.json()["username"] == "priya_k"


def test_admin_our_story_edit_and_red_theme_default(test_env):
    app = create_app()
    pub_default = get_new_client(app).get("/api/v1/public/store-info").json()
    assert pub_default["brand_primary_hex"] == "#9C2220"

    adm = _login_admin(app)
    r = adm.patch(
        "/api/v1/admin/settings",
        json={
            "our_story_heading": "Crafted in Shivamogga",
            "our_story_body": "First paragraph.\n\nSecond paragraph.",
            "our_story_mission": "Honest botanical skincare.",
            "our_story_vision": "Trusted Karnataka brand.",
        },
    )
    assert r.status_code == 200, r.text

    pub = get_new_client(app).get("/api/v1/public/store-info").json()
    assert pub["our_story_heading"] == "Crafted in Shivamogga"
    assert "Second paragraph." in pub["our_story_body"]
    assert pub["our_story_mission"] == "Honest botanical skincare."


def test_live_gst_breakdown_on_cart(test_env):
    app = create_app()
    adm = _login_admin(app)
    assert (
        adm.patch(
            "/api/v1/admin/settings",
            json={
                "gst_enabled": True,
                "gstin": "29ABCDE1234F1Z5",
                "business_state": "Karnataka",
                "default_gst_percent": 18,
                "gst_price_mode": "inclusive",
            },
        ).status_code
        == 200
    )

    cust = _register_customer(app, "gstbuyer@example.com", "GST Buyer", "9876503333")
    products = cust.get("/api/v1/products").json()
    assert cust.post("/api/v1/cart/items", json={"product_id": products[0]["id"], "quantity": 2}).status_code == 200

    cart = cust.get("/api/v1/cart").json()
    assert cart["gst_enabled"] is True
    assert Decimal(cart["total_gst_inr"]) > Decimal("0")
    assert Decimal(cart["taxable_value_inr"]) + Decimal(cart["total_gst_inr"]) == Decimal(cart["subtotal_inr"])
    assert Decimal(cart["cgst_inr"]) + Decimal(cart["sgst_inr"]) == Decimal(cart["total_gst_inr"])


def test_mock_payments_blocked_by_default_even_in_development(test_env, monkeypatch):
    """Ensure blank Razorpay keys + default APP_ENV=development NEVER allow fake paid orders."""
    app = create_app()
    assert get_settings().is_production is False
    assert get_settings().allow_mock_payments is False
    assert get_settings().mock_payments_allowed is False

    cust = _register_customer(app, "nomock@example.com", "No Mock", "9876503333")
    products = cust.get("/api/v1/products").json()

    # Checkout with online gateway is blocked when neither live keys nor ALLOW_MOCK_PAYMENTS=true
    addr = {
        "recipient_name": "No Mock",
        "mobile_number": "9876503333",
        "address_line1": "10 Main Road Basavana Ganguru",
        "city": "Shivamogga",
        "state": "Karnataka",
        "postal_code": "577204",
        "is_default": True,
    }
    assert cust.post("/api/v1/cart/items", json={"product_id": products[0]["id"], "quantity": 1}).status_code == 200
    blocked_checkout = cust.post(
        "/api/v1/checkout",
        json={"new_address": addr, "save_new_address": True, "payment_method": "gateway"},
    )
    assert blocked_checkout.status_code == 400

    # Place a COD order and prove /mock-signature is strictly forbidden (403), create-order fails clearly (503),
    # and webhooks signed with the public mock secret are rejected (400)
    cod = cust.post(
        "/api/v1/checkout",
        json={"new_address": addr, "save_new_address": False, "payment_method": "cod"},
    )
    assert cod.status_code == 201, cod.text
    order_num = cod.json()["order_number"]
    assert (
        cust.post("/api/v1/payments/razorpay/mock-signature", json={"order_number": order_num}).status_code
        == 403
    )
    assert (
        cust.post("/api/v1/payments/razorpay/create-order", json={"order_number": order_num}).status_code
        == 503
    )
    import hashlib, hmac
    wh_body = json.dumps({"event": "payment.captured"}).encode("utf-8")
    forged_mock_sig = hmac.new(
        b"mock_razorpay_secret_not_for_production", wh_body, hashlib.sha256
    ).hexdigest()
    assert (
        get_new_client(app).post(
            "/api/v1/payments/razorpay/webhook",
            content=wh_body,
            headers={"Content-Type": "application/json", "X-Razorpay-Signature": forged_mock_sig},
        ).status_code
        == 400
    )

    # Even if ALLOW_MOCK_PAYMENTS=true, APP_ENV=production MUST still refuse mock payments
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ALLOW_MOCK_PAYMENTS", "true")
    get_settings.cache_clear()
    assert get_settings().is_production is True
    assert get_settings().mock_payments_allowed is False
    assert (
        cust.post("/api/v1/payments/razorpay/mock-signature", json={"order_number": order_num}).status_code
        == 403
    )

    # Even in development with ALLOW_MOCK_PAYMENTS=true, VERCEL=1 MUST still refuse mock payments
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("VERCEL", "1")
    get_settings.cache_clear()
    assert get_settings().is_production is False
    assert get_settings().mock_payments_allowed is False
    assert (
        cust.post("/api/v1/payments/razorpay/mock-signature", json={"order_number": order_num}).status_code
        == 403
    )


def test_mocked_razorpay_success_failure_double_pay_webhook_and_refund(test_env, monkeypatch):
    monkeypatch.setenv("ALLOW_MOCK_PAYMENTS", "true")
    get_settings.cache_clear()
    app = create_app()
    assert get_settings().razorpay_configured is False  # Mock mode guaranteed
    assert get_settings().mock_payments_allowed is True

    cust = _register_customer(app, "rzp@example.com", "RZP Buyer", "9876504444")
    products = cust.get("/api/v1/products").json()
    order = _place_gateway_order(cust, products)
    order_num = order["order_number"]
    order_id = order["id"]

    # Double-click on Pay returns same Razorpay order ID idempotently
    r1 = cust.post("/api/v1/payments/razorpay/create-order", json={"order_number": order_num})
    r2 = cust.post("/api/v1/payments/razorpay/create-order", json={"order_number": order_num})
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["mock_mode"] is True
    assert r1.json()["razorpay_order_id"] == r2.json()["razorpay_order_id"]
    rzp_order_id = r1.json()["razorpay_order_id"]

    # Invalid signature fails with 400 and marks failed
    bad = cust.post(
        "/api/v1/payments/razorpay/verify",
        json={
            "order_number": order_num,
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": "pay_mock_bad",
            "razorpay_signature": "0" * 64,
        },
    )
    assert bad.status_code == 400

    # Valid mock signature succeeds
    sig_res = cust.post("/api/v1/payments/razorpay/mock-signature", json={"order_number": order_num})
    assert sig_res.status_code == 200
    verify_ok = cust.post(
        "/api/v1/payments/razorpay/verify",
        json={"order_number": order_num, **sig_res.json()},
    )
    assert verify_ok.status_code == 200
    assert verify_ok.json()["verified"] is True
    assert verify_ok.json()["idempotent_replay"] is False
    assert verify_ok.json()["payment_status"] == "paid"

    # Second verify replay is idempotent (no double payment)
    replay = cust.post(
        "/api/v1/payments/razorpay/verify",
        json={"order_number": order_num, **sig_res.json()},
    )
    assert replay.status_code == 200
    assert replay.json()["idempotent_replay"] is True

    # New create-order after paid is blocked with 409
    assert (
        cust.post("/api/v1/payments/razorpay/create-order", json={"order_number": order_num}).status_code
        == 409
    )

    # Webhook rejects bad signature
    wh_client = get_new_client(app)
    wh_body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {"payment": {"entity": {"order_id": rzp_order_id, "id": "pay_wh_1"}}},
        }
    ).encode("utf-8")
    assert (
        wh_client.post(
            "/api/v1/payments/razorpay/webhook",
            content=wh_body,
            headers={"Content-Type": "application/json", "X-Razorpay-Signature": "bad"},
        ).status_code
        == 400
    )

    # Valid webhook signature succeeds idempotently
    good_sig = compute_webhook_signature(wh_body)
    wh_ok = wh_client.post(
        "/api/v1/payments/razorpay/webhook",
        content=wh_body,
        headers={"Content-Type": "application/json", "X-Razorpay-Signature": good_sig},
    )
    assert wh_ok.status_code == 200
    assert wh_ok.json()["updated"] is False  # already paid

    # Admin refund + idempotent replay
    adm = _login_admin(app)
    rf1 = adm.post(f"/api/v1/admin/orders/{order_id}/refund", json={"reason": "Customer requested"})
    assert rf1.status_code == 200 and rf1.json()["refunded"] is True and rf1.json()["mock_mode"] is True
    rf2 = adm.post(f"/api/v1/admin/orders/{order_id}/refund", json={"reason": "Customer requested"})
    assert rf2.status_code == 200 and rf2.json()["idempotent_replay"] is True


def test_mocked_shiprocket_lifecycle_and_rbac(test_env, monkeypatch):
    monkeypatch.setenv("ALLOW_MOCK_PAYMENTS", "true")
    get_settings.cache_clear()
    app = create_app()
    assert get_settings().shiprocket_configured is False  # Mock mode guaranteed

    cust = _register_customer(app, "ship@example.com", "Ship Buyer", "9876505555")
    other = _register_customer(app, "other@example.com", "Other User", "9876506666")
    products = cust.get("/api/v1/products").json()
    order = _place_gateway_order(cust, products)
    order_id = order["id"]
    order_num = order["order_number"]

    adm = _login_admin(app)
    # Create shipment
    sc = adm.post(f"/api/v1/admin/orders/{order_id}/shiprocket/create")
    assert sc.status_code == 200 and sc.json()["mock_mode"] is True
    assert sc.json()["shiprocket_shipment_id"].startswith("SR-SHP-")

    # Assign AWB
    awb_res = adm.post(f"/api/v1/admin/orders/{order_id}/shiprocket/awb")
    assert awb_res.status_code == 200 and awb_res.json()["awb_code"].startswith("MOCKAWB")
    awb = awb_res.json()["awb_code"]

    # Owning customer can track; another customer gets 403
    assert cust.get(f"/api/v1/orders/{order_num}/shiprocket/track").status_code == 200
    assert other.get(f"/api/v1/orders/{order_num}/shiprocket/track").status_code == 403

    # Webhook token verification
    wh = get_new_client(app)
    assert wh.post("/api/v1/shipping/shiprocket/webhook", json={"awb": awb, "current_status": "Delivered"}).status_code == 401
    wh_ok = wh.post(
        "/api/v1/shipping/shiprocket/webhook",
        json={"awb": awb, "current_status": "Out for Delivery"},
        headers={"x-api-key": "mock_shiprocket_token_not_for_production"},
    )
    assert wh_ok.status_code == 200

    # Cancel shipment
    cc = adm.post(f"/api/v1/admin/orders/{order_id}/shiprocket/cancel")
    assert cc.status_code == 200 and cc.json()["status"] == "Cancelled"


def test_security_customer_blocked_from_admin_sqli_and_xss(test_env):
    app = create_app()
    cust = _register_customer(app, "sec@example.com", "Sec Tester", "9876507777")

    # Customer cannot access admin APIs
    for ep in ("/api/v1/admin/dashboard", "/api/v1/admin/orders", "/api/v1/admin/customers", "/api/v1/admin/coupons"):
        assert cust.get(ep).status_code in (401, 403), ep

    # SQL injection attempt in search safely returns 200 empty or normal results
    sqli = cust.get("/api/v1/products", params={"search": "' OR 1=1 --"})
    assert sqli.status_code == 200
    assert isinstance(sqli.json(), list)

    # XSS payload sanitized in Contact message
    xss = cust.post(
        "/api/v1/public/contact",
        json={
            "name": "<script>alert(1)</script>Visitor",
            "email": "xss@example.com",
            "phone": "9876508888",
            "subject": "<b>Hello</b>",
            "message": "<script>alert('xss')</script>Testing sanitization.",
        },
    )
    assert xss.status_code == 201
    adm = _login_admin(app)
    msgs = adm.get("/api/v1/admin/contact-messages").json()
    assert len(msgs) >= 1
    assert "<script>" not in msgs[0]["name"].lower()


def test_unified_login_for_customer_and_admins(test_env):
    app = create_app()

    # 1. Existing super_admin logs in via unified /api/v1/auth/login (email)
    u_adm = get_new_client(app)
    r_adm = u_adm.post(
        "/api/v1/auth/login",
        json={"email": "owner@karnatik.test", "password": "KarnatikBoss!2026"},
    )
    assert r_adm.status_code == 200
    body = r_adm.json()
    assert body["account_type"] == "admin"
    assert body["redirect_to"] == "/admin/dashboard"
    assert body["admin"]["role"] == "super_admin"
    assert u_adm.get("/api/v1/admin/auth/session").json()["authenticated"] is True
    assert u_adm.get("/api/v1/auth/session").json()["authenticated"] is False

    # 2. Newly created admin logs in via the SAME /api/v1/auth/login (username & email)
    created = u_adm.post(
        "/api/v1/admin/users",
        json={
            "display_name": "New Manager",
            "username": "new_mgr",
            "email": "newmgr@karnatik.test",
            "password": "ManagerPass!2026",
            "role_name": "store_manager",
        },
    )
    assert created.status_code == 201

    mgr_by_uname = get_new_client(app)
    rm = mgr_by_uname.post(
        "/api/v1/auth/login",
        json={"email": "new_mgr", "password": "ManagerPass!2026"},
    )
    assert rm.status_code == 200
    assert rm.json()["account_type"] == "admin"
    assert rm.json()["admin"]["username"] == "new_mgr"
    assert mgr_by_uname.get("/api/v1/admin/orders").status_code == 200
    assert mgr_by_uname.get("/api/v1/admin/dashboard").status_code == 403

    # 3. Customer logging in via unified /api/v1/auth/login stays customer-scoped and blocked from admin
    _register_customer(app, "shopper@example.com", "Shopper One", "9876509999")
    c_client = get_new_client(app)
    rc = c_client.post(
        "/api/v1/auth/login",
        json={"email": "shopper@example.com", "password": "SafePass!2026"},
    )
    assert rc.status_code == 200
    assert rc.json()["account_type"] == "customer"
    assert rc.json()["redirect_to"] == "/account"
    assert c_client.get("/api/v1/auth/session").json()["authenticated"] is True
    assert c_client.get("/api/v1/admin/auth/session").json()["authenticated"] is False
    assert c_client.get("/api/v1/admin/dashboard").status_code in (401, 403)


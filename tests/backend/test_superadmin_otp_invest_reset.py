"""Tests for Super-Admin investment ledger, strict report/reset RBAC, Delivery Person OTP, and timed top offers."""

from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.database import utcnow


def _register_and_login(app, email: str, name: str, mobile: str) -> TestClient:
    tc = TestClient(app)
    csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
    tc.headers.update({"X-CSRF-Token": csrf})
    res = tc.post(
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
    assert res.status_code == 201
    return tc


def _admin_login(app, identifier: str = "owner@karnatik.test", password: str = "KarnatikBoss!2026") -> TestClient:
    tc = TestClient(app)
    csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
    tc.headers.update({"X-CSRF-Token": csrf})
    res = tc.post("/api/v1/admin/auth/login", json={"email": identifier, "password": password})
    assert res.status_code == 200
    return tc


def test_super_admin_only_investments_reports_and_data_reset(test_env):
    from app.main import create_app

    app = create_app()
    super_adm = _admin_login(app)
    cust = _register_and_login(app, "ravi@example.com", "Ravi Kumar", "9876540001")

    with super_adm, cust:
        # Super Admin creates Store Manager and Delivery Person accounts
        assert (
            super_adm.post(
                "/api/v1/admin/users",
                json={
                    "display_name": "Branch Admin",
                    "username": "branch_mgr",
                    "email": "branch@karnatik.test",
                    "password": "MgrSecure!9021",
                    "role_name": "store_manager",
                },
            ).status_code
            == 201
        )
        assert (
            super_adm.post(
                "/api/v1/admin/users",
                json={
                    "display_name": "Delivery Partner",
                    "username": "deliv_one",
                    "email": "delivery@karnatik.test",
                    "password": "RiderOtp!7052",
                    "role_name": "order_staff",
                },
            ).status_code
            == 201
        )

        # Super Admin records ₹2500 soap capital investment
        inv = super_adm.post(
            "/api/v1/admin/investments",
            json={
                "title": "Cold-Pressed Coconut & Packaging Batch",
                "category": "raw_materials",
                "amount_inr": "2500.00",
                "notes": "Batch 1 oils & moulds",
            },
        )
        assert inv.status_code == 201
        inv_id = inv.json()["id"]

        inv_summary = super_adm.get("/api/v1/admin/investments")
        assert inv_summary.status_code == 200
        assert Decimal(inv_summary.json()["total_invested_inr"]) == Decimal("2500.00")

        # Customer places a real order
        prods = cust.get("/api/v1/products").json()
        soap = prods[0]
        assert cust.post("/api/v1/cart/items", json={"product_id": soap["id"], "quantity": 2}).status_code == 200
        order_res = cust.post(
            "/api/v1/checkout",
            json={
                "new_address": {
                    "recipient_name": "Ravi Kumar",
                    "mobile_number": "9876540001",
                    "address_line1": "15 Vidya Nagar",
                    "city": "Shivamogga",
                    "state": "Karnataka",
                    "postal_code": "577203",
                },
                "payment_method": "cod",
            },
        )
        assert order_res.status_code == 201

    # Store Manager & Delivery Person are strictly blocked from reports, dashboard financials,
    # investments, product wholesale cost, and factory data reset
    mgr = _admin_login(app, "branch_mgr", "MgrSecure!9021")
    deliv = _admin_login(app, "deliv_one", "RiderOtp!7052")
    with mgr, deliv:
        for restricted in (mgr, deliv):
            assert restricted.get("/api/v1/admin/dashboard").status_code == 403
            assert restricted.get("/api/v1/admin/reports/sales").status_code == 403
            assert restricted.get("/api/v1/admin/reports/export?format=csv").status_code == 403
            assert restricted.get("/api/v1/admin/investments").status_code == 403
            assert (
                restricted.post(
                    "/api/v1/admin/investments",
                    json={"title": "Test", "category": "other", "amount_inr": "100.00"},
                ).status_code
                == 403
            )
            assert (
                restricted.post(
                    "/api/v1/admin/data-reset",
                    json={
                        "scope": "orders_and_logs",
                        "current_password": "MgrSecure!9021",
                        "confirm_text": "RESET DATA",
                    },
                ).status_code
                == 403
            )
        # Manager cannot read wholesale cost_price_inr on products
        mgr_prods = mgr.get("/api/v1/admin/products").json()
        assert mgr_prods[0]["cost_price_inr"] is None

    # Super Admin deletes one investment entry, verifies wrong password / wrong phrase blocked on reset,
    # then performs orders_and_logs reset and full_factory_wipe while staying logged in
    with super_adm:
        assert super_adm.delete(f"/api/v1/admin/investments/{inv_id}").status_code == 200
        assert (
            super_adm.post(
                "/api/v1/admin/data-reset",
                json={
                    "scope": "orders_and_logs",
                    "current_password": "WrongPassword!99",
                    "confirm_text": "RESET DATA",
                },
            ).status_code
            == 401
        )
        assert (
            super_adm.post(
                "/api/v1/admin/data-reset",
                json={
                    "scope": "full_factory_wipe",
                    "current_password": "KarnatikBoss!2026",
                    "confirm_text": "RESET DATA",
                },
            ).status_code
            == 400
        )

        # Reset orders only (products remain)
        r_orders = super_adm.post(
            "/api/v1/admin/data-reset",
            json={
                "scope": "orders_and_logs",
                "current_password": "KarnatikBoss!2026",
                "confirm_text": "RESET DATA",
            },
        )
        assert r_orders.status_code == 200 and r_orders.json()["deleted_counts"]["orders"] == 1
        assert len(super_adm.get("/api/v1/admin/products").json()) >= 1

        # Full factory wipe deletes all products, customers, investments & coupons while keeping Super Admin
        wipe = super_adm.post(
            "/api/v1/admin/data-reset",
            json={
                "scope": "full_factory_wipe",
                "current_password": "KarnatikBoss!2026",
                "confirm_text": "DELETE ALL DATA",
            },
        )
        assert wipe.status_code == 200
        assert super_adm.get("/api/v1/admin/products").json() == []
        assert super_adm.get("/api/v1/admin/auth/me").status_code == 200


def test_flipkart_delivery_otp_flow_verified_purchase_and_timed_top_offer(test_env):
    from app.main import create_app

    app = create_app()
    super_adm = _admin_login(app)
    cust = _register_and_login(app, "sita@example.com", "Sita Rao", "9876599999")

    with super_adm:
        # Timed Top Offer configuration (active now + expired check)
        now = utcnow()
        promo = super_adm.patch(
            "/api/v1/admin/promo-banner",
            json={
                "promo_banner_enabled": True,
                "promo_banner_text": "Monsoon Mega Sale — Flat 20% OFF",
                "promo_offer_percent": "20.00",
                "promo_offer_code": "MONSOON20",
                "promo_starts_at": (now - timedelta(minutes=10)).isoformat(),
                "promo_ends_at": (now + timedelta(hours=2)).isoformat(),
            },
        )
        assert promo.status_code == 200 and promo.json()["promo_offer_live"] is True
        pub_info = cust.get("/api/v1/public/store-info").json()
        assert pub_info["promo_offer_live"] is True
        assert Decimal(pub_info["promo_offer_percent"]) == Decimal("20.00")
        assert pub_info["promo_offer_code"] == ""
        adm_settings = super_adm.get("/api/v1/admin/settings").json()
        assert adm_settings["promo_offer_code"] == "MONSOON20"

        # Create Delivery Person
        deliv_created = super_adm.post(
            "/api/v1/admin/users",
            json={
                "display_name": "Ramesh Delivery",
                "username": "ramesh_deliv",
                "email": "ramesh@karnatik.test",
                "password": "CourierOtp!8043",
                "role_name": "order_staff",
            },
        )
        assert deliv_created.status_code == 201
        deliv_id = deliv_created.json()["id"]

    with cust:
        soap = cust.get("/api/v1/products").json()[0]
        assert cust.post("/api/v1/cart/items", json={"product_id": soap["id"], "quantity": 1}).status_code == 200
        ord_res = cust.post(
            "/api/v1/checkout",
            json={
                "new_address": {
                    "recipient_name": "Sita Rao",
                    "mobile_number": "9876599999",
                    "address_line1": "24 Gandhi Bazaar",
                    "city": "Shivamogga",
                    "state": "Karnataka",
                    "postal_code": "577202",
                },
                "payment_method": "cod",
            },
        )
        assert ord_res.status_code == 201
        order_id = ord_res.json()["id"]
        order_num = ord_res.json()["order_number"]

    deliv = _admin_login(app, "ramesh_deliv", "CourierOtp!8043")
    with super_adm, deliv, cust:
        # Progress order to out_for_delivery (auto-generates Customer OTP) & assign delivery agent
        for st in ("order_confirmed", "processing", "shipped", "out_for_delivery"):
            assert (
                super_adm.patch(f"/api/v1/admin/orders/{order_id}/status", json={"status": st}).status_code
                == 200
            )
        assign = super_adm.patch(
            f"/api/v1/admin/orders/{order_id}/assign-delivery",
            json={"delivery_user_id": deliv_id, "generate_otp": False},
        )
        assert assign.status_code == 200 and assign.json()["delivery_otp_ready"] is True
        # Delivery Person & Admin JSON must NEVER reveal plaintext customer OTP
        assert assign.json()["customer_delivery_otp"] is None
        assert deliv.get(f"/api/v1/admin/orders/{order_id}").json()["customer_delivery_otp"] is None

        # Customer sees 6-digit OTP in their order tracking response
        cust_order = cust.get(f"/api/v1/orders/{order_num}").json()
        otp_code = cust_order["customer_delivery_otp"]
        assert otp_code is not None and len(otp_code) == 6 and otp_code.isdigit()

        # Delivery Person cannot mark delivered without OTP (403)
        assert (
            deliv.patch(
                f"/api/v1/admin/orders/{order_id}/status",
                json={"status": "delivered"},
            ).status_code
            == 403
        )
        # Delivery Person entering wrong OTP is rejected (400)
        assert (
            deliv.post(
                f"/api/v1/admin/orders/{order_id}/verify-delivery-otp",
                json={"otp": "000000"},
            ).status_code
            == 400
        )

        # Super Admin regenerates OTP -> Delivery Person must use the newest OTP
        assert super_adm.post(f"/api/v1/admin/orders/{order_id}/generate-delivery-otp").status_code == 200
        new_otp = cust.get(f"/api/v1/orders/{order_num}").json()["customer_delivery_otp"]
        assert len(new_otp) == 6 and new_otp.isdigit()

        # Delivery Person verifies matching OTP -> order delivered & COD marked paid
        verified = deliv.post(
            f"/api/v1/admin/orders/{order_id}/verify-delivery-otp",
            json={"otp": new_otp, "note": "Handed over at gate", "location": "Shivamogga"},
        )
        assert verified.status_code == 200
        assert verified.json()["status"] == "delivered"
        assert verified.json()["payment_status"] == "paid"
        assert verified.json()["delivery_otp_verified_at"] is not None

        # After delivery, customer review receives Flipkart/Amazon style Verified Purchase badge
        rev = cust.post(
            f"/api/v1/products/{soap['slug']}/reviews",
            json={"rating": 5, "title": "Loved it", "comment": "Smooth natural lather and fast OTP delivery!"},
        )
        assert rev.status_code == 201 and rev.json()["verified_purchase"] is True
        detail = cust.get(f"/api/v1/products/{soap['slug']}").json()
        assert detail["reviews"][0]["verified_purchase"] is True

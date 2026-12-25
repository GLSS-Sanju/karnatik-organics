"""Tests for notifications, CRM 10-25d reminders, 15-min stock holds, coupons, 24h cancel lock, and admin users."""

from datetime import timedelta
import hashlib
import hmac
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import get_session_factory, utcnow
from app.core.security import verify_webhook_signature
from app.models.operations import CrmFollowup
from app.models.order import InventoryReservation, Order
from app.models.product import Inventory, Product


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


def _admin_client(app, identifier: str = "owner@karnatik.test", password: str = "KarnatikBoss!2026") -> TestClient:
    tc = TestClient(app)
    csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
    tc.headers.update({"X-CSRF-Token": csrf})
    res = tc.post("/api/v1/admin/auth/login", json={"email": identifier, "password": password})
    assert res.status_code == 200
    return tc


def test_order_notifications_crm_two_reminders_delivery_date_and_24h_lock(test_env):
    from app.main import create_app

    app = create_app()
    cust = _register_and_login(app, "meera@example.com", "Meera Nair", "9876501234")
    adm = _admin_client(app)

    with cust, adm:
        prods = cust.get("/api/v1/products").json()
        soap = prods[0]

        # Wishlist, payment pref & GPS verification checks
        assert cust.post(f"/api/v1/account/wishlist/{soap['id']}").status_code == 201
        assert len(cust.get("/api/v1/account/wishlist").json()) == 1
        assert cust.delete(f"/api/v1/account/wishlist/{soap['id']}").status_code == 200

        pref = cust.put(
            "/api/v1/account/payment-preference",
            json={"preferred_method": "cod", "saved_upi_vpa": "meera@okicici"},
        )
        assert pref.status_code == 200 and pref.json()["saved_upi_vpa"] == "meera@okicici"

        gps = cust.post(
            "/api/v1/checkout/verify-location",
            json={
                "postal_code": "577204",
                "state": "Karnataka",
                "gps_latitude": 13.9299,
                "gps_longitude": 75.5681,
            },
        )
        assert gps.status_code == 200 and gps.json()["gps_verified"] is True

        # Place order for 3 soaps
        assert cust.post("/api/v1/cart/items", json={"product_id": soap["id"], "quantity": 3}).status_code == 200
        res = cust.post(
            "/api/v1/checkout",
            json={
                "new_address": {
                    "recipient_name": "Meera Nair",
                    "mobile_number": "9876501234",
                    "address_line1": "12 MG Road",
                    "city": "Shivamogga",
                    "state": "Karnataka",
                    "postal_code": "577204",
                    "is_default": True,
                },
                "payment_method": "cod",
                "gps_latitude": 13.9299,
                "gps_longitude": 75.5681,
                "gps_verified": True,
            },
        )
        assert res.status_code == 201
        order = res.json()
        assert order["can_cancel"] is True
        assert order["gps_verified"] is True

        # Instant Admin notification records customer mobile, soap count & items
        notifs = adm.get("/api/v1/admin/notifications").json()
        assert any(
            n["notification_type"] == "new_order"
            and n["soap_count"] == 3
            and "Meera Nair" in n["message"]
            and "9876501234" in n["message"]
            for n in notifs
        )

        # Buy Again contains ordered soap
        buy_again = cust.get("/api/v1/account/buy-again").json()
        assert any(p["id"] == soap["id"] for p in buy_again)

        # Admin confirms with explicit delivery date & updates Packing -> Near Location
        exp_date = (utcnow() + timedelta(days=4)).isoformat()
        conf = adm.patch(
            f"/api/v1/admin/orders/{order['id']}/status",
            json={
                "status": "order_confirmed",
                "expected_delivery_date": exp_date,
                "tracking_stage": "Confirmed",
                "tracking_location": "Shivamogga Dispatch Desk",
                "note": "Fresh batch confirmed",
            },
        )
        assert conf.status_code == 200 and conf.json()["expected_delivery_date"] is not None

        pack = adm.patch(
            f"/api/v1/admin/orders/{order['id']}/status",
            json={
                "status": "processing",
                "tracking_stage": "Packing",
                "tracking_location": "Shivamogga Studio",
            },
        )
        assert pack.status_code == 200 and pack.json()["tracking_stage"] == "Packing"

        cust_notifs = cust.get("/api/v1/account/notifications").json()
        assert len(cust_notifs) >= 3
        assert cust.post("/api/v1/account/notifications/read-all").status_code == 200

        # CRM 10-25 day 2-time reminder triggers once each due date arrives
        db = get_session_factory()()
        try:
            crm = db.execute(select(CrmFollowup)).scalar_one()
            assert (crm.reminder_1_due_at.replace(tzinfo=None) - crm.created_at.replace(tzinfo=None)).days == 10
            assert (crm.reminder_2_due_at.replace(tzinfo=None) - crm.created_at.replace(tzinfo=None)).days == 22
            crm.reminder_1_due_at = utcnow() - timedelta(hours=1)
            db.commit()
        finally:
            db.close()

        notifs_after_1 = adm.get("/api/v1/admin/notifications").json()
        assert sum(1 for n in notifs_after_1 if n["notification_type"] == "crm_reminder_1") == 1

        db = get_session_factory()()
        try:
            crm = db.execute(select(CrmFollowup)).scalar_one()
            crm.reminder_2_due_at = utcnow() - timedelta(hours=1)
            db.commit()
        finally:
            db.close()

        notifs_after_2 = adm.get("/api/v1/admin/notifications").json()
        assert sum(1 for n in notifs_after_2 if n["notification_type"] == "crm_reminder_2") == 1

        crm_list = adm.get("/api/v1/admin/crm/followups").json()
        assert len(crm_list) == 1 and crm_list[0]["customer_mobile"] == "9876501234"
        assert (
            adm.patch(
                f"/api/v1/admin/crm/followups/{crm_list[0]['id']}",
                json={"status": "contacted", "admin_notes": "Called customer on WhatsApp"},
            ).status_code
            == 200
        )

        # Processing stage already locks customer self-cancel; also verify 24h lock on order_confirmed
        proc_view = cust.get(f"/api/v1/orders/{order['order_number']}").json()
        assert proc_view["can_cancel"] is False
        assert "processing" in (proc_view["cancel_locked_reason"] or "").lower()

        db = get_session_factory()()
        try:
            db_order = db.execute(select(Order).where(Order.order_number == order["order_number"])).scalar_one()
            db_order.status = "order_confirmed"
            db_order.created_at = utcnow() - timedelta(hours=25)
            db.commit()
        finally:
            db.close()

        aged = cust.get(f"/api/v1/orders/{order['order_number']}").json()
        assert aged["can_cancel"] is False
        assert "24-hour" in (aged["cancel_locked_reason"] or "")
        assert (
            cust.post(f"/api/v1/orders/{order['order_number']}/cancel", json={"reason": "Late"}).status_code
            == 409
        )


def test_15min_low_stock_reservation_blocks_concurrent_buyer_until_expiry(test_env):
    from app.main import create_app

    app = create_app()
    buyer_a = _register_and_login(app, "buyera@example.com", "Buyer One", "9876511111")
    buyer_b = _register_and_login(app, "buyerb@example.com", "Buyer Two", "9876522222")

    with buyer_a, buyer_b:
        prods = buyer_a.get("/api/v1/products").json()
        target = prods[0]

        # Set inventory to exactly 1 unit
        db = get_session_factory()()
        try:
            inv = db.execute(
                select(Inventory).where(Inventory.product_id == Product.id).join(Product, Product.id == Inventory.product_id).where(Product.slug == target["slug"])
            ).scalar_one()
            inv.available_quantity = 1
            db.commit()
        finally:
            db.close()

        assert buyer_a.post("/api/v1/cart/items", json={"product_id": target["id"], "quantity": 1}).status_code == 200
        assert buyer_b.post("/api/v1/cart/items", json={"product_id": target["id"], "quantity": 1}).status_code == 200

        # Buyer A claims the 15-minute checkout lock
        hold_a = buyer_a.post("/api/v1/checkout/reserve")
        assert hold_a.status_code == 200 and hold_a.json()["hold_minutes"] == 15

        # Buyer B sees 409 lock conflict while A holds the single bar
        hold_b = buyer_b.post("/api/v1/checkout/reserve")
        assert hold_b.status_code == 409
        assert "temporarily held" in hold_b.json()["error"]["message"]

        # Simulate A's 15-minute lock expiring without ordering
        db = get_session_factory()()
        try:
            for r in db.execute(select(InventoryReservation)).scalars():
                r.expires_at = utcnow() - timedelta(seconds=5)
            db.commit()
        finally:
            db.close()

        # Now Buyer B acquires the lock and completes the order
        hold_b2 = buyer_b.post("/api/v1/checkout/reserve")
        assert hold_b2.status_code == 200
        order_b = buyer_b.post(
            "/api/v1/checkout",
            json={
                "new_address": {
                    "recipient_name": "Buyer Two",
                    "mobile_number": "9876522222",
                    "address_line1": "88 Indiranagar",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "postal_code": "560038",
                },
                "payment_method": "cod",
            },
        )
        assert order_b.status_code == 201


def test_coupons_single_use_member_cap_lucky_range_discounts_pnl_and_admin_team(test_env):
    from app.main import create_app

    app = create_app()
    adm = _admin_client(app)
    cust1 = _register_and_login(app, "lucky1@example.com", "Lucky One", "9876533333")
    cust2 = _register_and_login(app, "lucky2@example.com", "Lucky Two", "9876544444")

    with adm, cust1, cust2:
        # Super Admin creates single-use, 1-member-capped lucky 10-15% festival coupon FESTIVAL27
        c_res = adm.post(
            "/api/v1/admin/coupons",
            json={
                "code": "FESTIVAL27",
                "description": "Lucky 10-15% Festival Offer",
                "discount_mode": "lucky_range",
                "lucky_min_percent": 10,
                "lucky_max_percent": 15,
                "max_redemptions": 1,
                "single_use_per_user": True,
                "is_promoted": True,
                "is_active": True,
            },
        )
        assert c_res.status_code == 201

        offers = cust1.get("/api/v1/public/offers").json()
        assert any(
            o["description"] == "Lucky 10-15% Festival Offer"
            and o["slots_remaining"] == 1
            and "code" not in o
            for o in offers
        )

        # Admin sets product discount & cost price for P&L dashboard
        prods = adm.get("/api/v1/admin/products").json()
        soap = prods[0]
        upd_prod = adm.patch(
            f"/api/v1/admin/products/{soap['id']}",
            json={"discount_percent": "10.00", "cost_price_inr": "85.00"},
        )
        assert upd_prod.status_code == 200
        assert Decimal(upd_prod.json()["effective_price_inr"]) < Decimal(upd_prod.json()["price_inr"])

        assert cust1.post("/api/v1/cart/items", json={"product_id": soap["id"], "quantity": 2}).status_code == 200
        prev = cust1.post("/api/v1/checkout/apply-coupon", json={"code": "FESTIVAL27"})
        assert prev.status_code == 200
        pct = Decimal(prev.json()["applied_percent"])
        assert Decimal("10.00") <= pct <= Decimal("15.00")

        chk1 = cust1.post(
            "/api/v1/checkout",
            json={
                "new_address": {
                    "recipient_name": "Lucky One",
                    "mobile_number": "9876533333",
                    "address_line1": "21 Jayanagar",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "postal_code": "560011",
                },
                "payment_method": "cod",
                "coupon_code": "FESTIVAL27",
            },
        )
        assert chk1.status_code == 201
        assert chk1.json()["coupon_code"] == "FESTIVAL27" and Decimal(chk1.json()["discount_inr"]) > 0

        # Customer 2 cannot exceed the 1-member limit
        assert cust2.post("/api/v1/cart/items", json={"product_id": soap["id"], "quantity": 1}).status_code == 200
        assert cust2.post("/api/v1/checkout/apply-coupon", json={"code": "FESTIVAL27"}).status_code == 409

        # Dashboard P&L shows profit & discounts
        dash = adm.get("/api/v1/admin/dashboard").json()
        assert Decimal(dash["total_discounts_inr"]) > 0
        assert Decimal(dash["total_cost_inr"]) == Decimal("170.00")
        assert Decimal(dash["net_profit_inr"]) > 0

        # Admin creates multiple admins (up to 6+ team accounts) & edits team/own username + password
        for idx, (disp, uname, email_addr, rname) in enumerate(
            [
                ("Ops Manager", "ops_admin", "ops@karnatik.test", "store_manager"),
                ("Inventory Lead", "inv_admin", "inv@karnatik.test", "store_manager"),
                ("Orders Lead", "ord_admin", "ord@karnatik.test", "order_staff"),
                ("CRM Lead", "crm_admin", "crm@karnatik.test", "store_manager"),
                ("Support Admin", "sup_admin", "sup@karnatik.test", "order_staff"),
            ],
            start=1,
        ):
            created = adm.post(
                "/api/v1/admin/users",
                json={
                    "display_name": disp,
                    "username": uname,
                    "email": email_addr,
                    "password": f"TeamAdmin!{idx}2026",
                    "role_name": rname,
                },
            )
            assert created.status_code == 201 and created.json()["username"] == uname

        team_list = adm.get("/api/v1/admin/users")
        assert team_list.status_code == 200 and len(team_list.json()) >= 6

        ops_row = next(a for a in team_list.json() if a["username"] == "ops_admin")
        upd_other = adm.patch(
            f"/api/v1/admin/users/{ops_row['id']}",
            json={"username": "ops_mgr_v2", "new_password": "ManagerReset!2026"},
        )
        assert upd_other.status_code == 200 and upd_other.json()["username"] == "ops_mgr_v2"

    # Non-super-admin (store_manager) cannot list or create admin accounts (403 Forbidden),
    # while still able to rotate own username & password via /admin/auth/credentials.
    ops = _admin_client(app, identifier="ops_mgr_v2", password="ManagerReset!2026")
    with ops:
        assert ops.get("/api/v1/admin/users").status_code == 403
        assert (
            ops.post(
                "/api/v1/admin/users",
                json={
                    "display_name": "Rogue Admin",
                    "username": "rogue_adm",
                    "email": "rogue@karnatik.test",
                    "password": "RogueAdmin!2026",
                    "role_name": "super_admin",
                },
            ).status_code
            == 403
        )
        upd_creds = ops.patch(
            "/api/v1/admin/auth/credentials",
            json={
                "current_password": "ManagerReset!2026",
                "username": "ops_lead",
                "new_password": "LeadSecNew!2026",
                "confirm_password": "LeadSecNew!2026",
            },
        )
        assert upd_creds.status_code == 200 and upd_creds.json()["username"] == "ops_lead"

    # Re-login with new username + new password works (and bootstrapped admin works by username too)
    ops2 = _admin_client(app, identifier="ops_lead", password="LeadSecNew!2026")
    with ops2:
        assert ops2.get("/api/v1/admin/auth/me").json()["username"] == "ops_lead"

    owner_by_uname = _admin_client(app, identifier="owner", password="KarnatikBoss!2026")
    with owner_by_uname:
        assert owner_by_uname.get("/api/v1/admin/auth/me").json()["role"] == "super_admin"

    # Webhook signature helper test (SHA-512 & SHA-256)
    payload = b'{"event":"payment.captured"}'
    sig512 = "sha512=" + hmac.new(b"hook-secret", payload, hashlib.sha512).hexdigest()
    assert verify_webhook_signature(payload, sig512, "hook-secret") is True
    assert verify_webhook_signature(payload, "sha512=0000", "hook-secret") is False

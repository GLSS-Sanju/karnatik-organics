"""Shopping cart, backend pricing, stock limits, cancellation, and full E2E customer/admin journeys."""

from decimal import Decimal

from fastapi.testclient import TestClient


def test_cart_stock_validation_and_backend_price_authority(client: TestClient):
    # Register customer
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Shetty",
            "email": "priya@example.com",
            "mobile_number": "9876543212",
            "password": "StrongUser@2026",
            "confirm_password": "StrongUser@2026",
            "terms_accepted": True,
        },
    )
    assert reg.status_code == 201

    products = client.get("/api/v1/products").json()
    target = products[0]
    avail = target["available_quantity"]

    # Exceeding stock fails with 409
    over = client.post(
        "/api/v1/cart/items",
        json={"product_id": target["id"], "quantity": avail + 1},
    )
    assert over.status_code == 409

    # Add 2 items
    add = client.post("/api/v1/cart/items", json={"product_id": target["id"], "quantity": 2})
    assert add.status_code == 200
    cart = add.json()
    expected_sub = Decimal(target["price_inr"]) * 2
    assert Decimal(cart["subtotal_inr"]) == expected_sub
    # Default shipping 60.00 applies when subtotal < 799.00
    assert Decimal(cart["shipping_charge_inr"]) == Decimal("60.00")
    assert Decimal(cart["total_inr"]) == expected_sub + Decimal("60.00")

    # Update quantity to 1
    upd = client.patch(f"/api/v1/cart/items/{target['id']}", json={"quantity": 1})
    assert upd.status_code == 200
    assert upd.json()["item_count"] == 1

    # Remove item
    rem = client.delete(f"/api/v1/cart/items/{target['id']}")
    assert rem.status_code == 200
    assert rem.json()["item_count"] == 0


def test_full_customer_and_admin_e2e_journey(test_env):
    from app.main import create_app
    app = create_app()
    with TestClient(app) as cust, TestClient(app) as adm:
        for tc in (cust, adm):
            csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
            tc.headers.update({"X-CSRF-Token": csrf})

        # 1. Customer registers -> logs out -> logs in
        assert (
            cust.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Kiran Gowda",
                    "email": "kiran@example.com",
                    "mobile_number": "9988776655",
                    "password": "StrongUser@2026",
                    "confirm_password": "StrongUser@2026",
                    "terms_accepted": True,
                },
            ).status_code
            == 201
        )
        cust.post("/api/v1/auth/logout")
        assert (
            cust.post(
                "/api/v1/auth/login",
                json={"email": "kiran@example.com", "password": "StrongUser@2026"},
            ).status_code
            == 200
        )

        # 2. Browse initial 5 soaps & view Coconut Radiance detail
        prods = cust.get("/api/v1/products").json()
        names = {p["name"] for p in prods}
        assert {
            "Coconut Radiance",
            "Lemon Fresh",
            "Marine Green",
            "French Rose",
            "Lavender Meadow",
        }.issubset(names)

        coconut = cust.get("/api/v1/products/coconut-radiance").json()
        initial_stock = coconut["available_quantity"]

        # 3. Add to cart & checkout via COD
        assert cust.post("/api/v1/cart/items", json={"product_id": coconut["id"], "quantity": 2}).status_code == 200
        checkout = cust.post(
            "/api/v1/checkout",
            json={
                "new_address": {
                    "recipient_name": "Kiran Gowda",
                    "mobile_number": "9988776655",
                    "address_line1": "42 Jayanagar 4th Block",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "postal_code": "560011",
                    "is_default": True,
                },
                "payment_method": "cod",
            },
        )
        assert checkout.status_code == 201
        order = checkout.json()
        assert order["status"] == "order_placed"
        assert order["payment_status"] == "pending_collection"

        # Stock decremented atomically
        after_stock = cust.get("/api/v1/products/coconut-radiance").json()["available_quantity"]
        assert after_stock == initial_stock - 2

        # 4. Admin logs in -> views dashboard -> views customer (no password hashes!) -> manages product -> updates order
        adm_login = adm.post(
            "/api/v1/admin/auth/login",
            json={"email": "owner@karnatik.test", "password": "KarnatikBoss!2026"},
        )
        assert adm_login.status_code == 200

        dash = adm.get("/api/v1/admin/dashboard").json()
        assert dash["total_orders"] == 1
        assert dash["total_customers"] == 1

        custs = adm.get("/api/v1/admin/customers").json()
        assert len(custs) == 1
        assert "password_hash" not in custs[0]
        assert "password" not in custs[0]

        # Admin confirms -> processes -> ships -> delivers order
        for nxt in ("order_confirmed", "processing", "shipped", "out_for_delivery", "delivered"):
            upd = adm.patch(
                f"/api/v1/admin/orders/{order['id']}/status",
                json={"status": nxt, "note": f"Moved to {nxt}"},
            )
            assert upd.status_code == 200
            assert upd.json()["status"] == nxt

        # COD automatically marked paid upon delivery
        tracked = cust.get(f"/api/v1/orders/{order['order_number']}").json()
        assert tracked["status"] == "delivered"
        assert tracked["payment_status"] == "paid"
        assert len(tracked["status_history"]) == 6

        # Customer cannot cancel already delivered order
        assert (
            cust.post(
                f"/api/v1/orders/{order['order_number']}/cancel",
                json={"reason": "Too late"},
            ).status_code
            == 409
        )

        # Reports CSV & XLSX export succeed
        csv_res = adm.get("/api/v1/admin/reports/export?format=csv&period=daily")
        assert csv_res.status_code == 200
        assert "Karnatik Organics Sales Report" in csv_res.text

        xlsx_res = adm.get("/api/v1/admin/reports/export?format=xlsx&period=daily")
        assert xlsx_res.status_code == 200
        assert len(xlsx_res.content) > 1000


def test_order_cancellation_restores_inventory(client: TestClient):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Cancel Tester",
            "email": "cancel@example.com",
            "mobile_number": "9876543299",
            "password": "StrongUser@2026",
            "confirm_password": "StrongUser@2026",
            "terms_accepted": True,
        },
    )
    prod = client.get("/api/v1/products/lemon-fresh").json()
    before = prod["available_quantity"]

    assert client.post("/api/v1/cart/items", json={"product_id": prod["id"], "quantity": 3}).status_code == 200
    checkout_res = client.post(
        "/api/v1/checkout",
        json={
            "new_address": {
                "recipient_name": "Cancel Tester",
                "mobile_number": "9876543299",
                "address_line1": "100 Palace Road",
                "city": "Mysuru",
                "state": "Karnataka",
                "postal_code": "570001",
            },
            "payment_method": "cod",
        },
    )
    assert checkout_res.status_code == 201
    order = checkout_res.json()

    assert client.get("/api/v1/products/lemon-fresh").json()["available_quantity"] == before - 3

    cancelled = client.post(
        f"/api/v1/orders/{order['order_number']}/cancel",
        json={"reason": "Changed mind"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.get("/api/v1/products/lemon-fresh").json()["available_quantity"] == before


def test_atomic_checkout_rollback_reviews_and_seo_endpoints(test_env):
    from sqlalchemy import select
    from app.core.database import get_session_factory
    from app.main import create_app
    from app.models.product import Inventory, Product

    app = create_app()
    with TestClient(app) as tc1, TestClient(app) as tc2:
        for tc in (tc1, tc2):
            csrf = tc.get("/api/v1/auth/csrf").json()["csrf_token"]
            tc.headers.update({"X-CSRF-Token": csrf})

        # Health, sitemap.xml, robots.txt
        assert tc1.get("/api/v1/health").json()["status"] == "ok"
        sitemap = tc1.get("/sitemap.xml")
        assert sitemap.status_code == 200
        assert 'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"' in sitemap.text
        assert "<priority>1.0</priority>" in sitemap.text
        assert "/shop?category=handmade-soaps" in sitemap.text
        assert "/products/coconut-radiance" in sitemap.text
        assert "<image:loc>" in sitemap.text
        assert tc1.get("/api/v1/seo/sitemap.xml").status_code == 200
        robots = tc1.get("/robots.txt")
        assert robots.status_code == 200 and "Disallow: /admin/" in robots.text

        tc1.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Buyer One",
                "email": "buyer1@example.com",
                "mobile_number": "9876543201",
                "password": "StrongUser@2026",
                "confirm_password": "StrongUser@2026",
                "terms_accepted": True,
            },
        )
        tc2.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Buyer Two",
                "email": "buyer2@example.com",
                "mobile_number": "9876543202",
                "password": "StrongUser@2026",
                "confirm_password": "StrongUser@2026",
                "terms_accepted": True,
            },
        )

        # Set Marine Green stock to 2 units directly in DB, and test two carts competing for it
        db = get_session_factory()()
        try:
            marine = db.execute(select(Product).where(Product.slug == "marine-green")).scalar_one()
            inv = db.execute(select(Inventory).where(Inventory.product_id == marine.id)).scalar_one()
            inv.available_quantity = 2
            db.commit()
            marine_id = str(marine.id)
        finally:
            db.close()

        coconut = tc1.get("/api/v1/products/coconut-radiance").json()
        coco_before = coconut["available_quantity"]

        # Both buyers put 2 Coconut Radiance + 2 Marine Green in cart
        for tc in (tc1, tc2):
            assert tc.post("/api/v1/cart/items", json={"product_id": coconut["id"], "quantity": 1}).status_code == 200
            assert tc.post("/api/v1/cart/items", json={"product_id": marine_id, "quantity": 2}).status_code == 200

        addr = {
            "recipient_name": "Buyer",
            "mobile_number": "9876543201",
            "address_line1": "55 Indiranagar",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560038",
        }
        assert tc1.post("/api/v1/checkout", json={"new_address": addr, "payment_method": "cod"}).status_code == 201

        # Second buyer's checkout fails on Marine Green and MUST NOT deduct Coconut Radiance!
        conflict = tc2.post("/api/v1/checkout", json={"new_address": addr, "payment_method": "cod"})
        assert conflict.status_code == 409
        assert tc1.get("/api/v1/products/coconut-radiance").json()["available_quantity"] == coco_before - 1

        # Buyer 1 leaves a review
        rev = tc1.post(
            "/api/v1/products/coconut-radiance/reviews",
            json={"rating": 5, "title": "Great bar", "comment": "Mild lather and lovely finish."},
        )
        assert rev.status_code == 201
        detail = tc1.get("/api/v1/products/coconut-radiance").json()
        assert detail["review_count"] == 1
        assert detail["average_rating"] == 5.0

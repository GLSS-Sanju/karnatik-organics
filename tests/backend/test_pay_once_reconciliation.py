"""Backend tests for pay-once idempotency, double-payment blocking, and admin reconciliation."""

from __future__ import annotations

from sqlalchemy import select

from app.core.database import get_session_factory
from app.models.product import Product
from tests.backend.test_homepage_features import _login_admin, _register_and_login_customer


def test_checkout_idempotency_prevents_duplicate_orders_and_double_payment(client):
    _register_and_login_customer(client)
    db = get_session_factory()()
    try:
        prod = db.execute(select(Product)).scalars().first()
        assert prod is not None
        prod_id = str(prod.id)
    finally:
        db.close()

    assert client.post("/api/v1/cart/items", json={"product_id": prod_id, "quantity": 1}).status_code == 200

    payload = {
        "new_address": {
            "recipient_name": "Asha Customer",
            "mobile_number": "9876543210",
            "address_line1": "12 Gandhi Road",
            "city": "Shivamogga",
            "state": "Karnataka",
            "postal_code": "577204",
            "is_default": True,
        },
        "payment_method": "cod",
    }
    idem_headers = {"X-Idempotency-Key": "checkout-attempt-0001"}
    r1 = client.post("/api/v1/checkout", json=payload, headers=idem_headers)
    assert r1.status_code == 201, r1.text
    order_id = r1.json()["id"]
    order_num = r1.json()["order_number"]

    # Double-tap / retry with SAME idempotency key returns EXACT SAME order (no duplicate order!)
    r2 = client.post("/api/v1/checkout", json=payload, headers=idem_headers)
    assert r2.status_code == 201, r2.text
    assert r2.json()["id"] == order_id
    assert r2.json()["order_number"] == order_num

    # Admin marks order paid ONCE -> allowed
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    p1 = client.patch(f"/api/v1/admin/orders/{order_id}/payment", json={"payment_status": "paid"})
    assert p1.status_code == 200, p1.text

    # Re-marking same order paid AGAIN -> blocked with 409 Conflict
    p2 = client.patch(f"/api/v1/admin/orders/{order_id}/payment", json={"payment_status": "paid"})
    assert p2.status_code == 409

    # Reconciliation reports healthy state
    recon = client.get("/api/v1/admin/orders/reconciliation")
    assert recon.status_code == 200, recon.text
    assert recon.json()["healthy"] is True
    assert recon.json()["checked_orders"] == 1

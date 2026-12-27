"""GST calculation engine, invoice snapshots, and admin GST settings tests."""

from decimal import Decimal

from app.services.gst_service import compute_order_gst_breakdown, is_valid_gstin
from tests.backend.test_homepage_features import _login_admin, _register_and_login_customer


def test_gstin_validation_and_inclusive_exclusive_math():
    assert is_valid_gstin("29ABCDE1234F1Z5") is True
    assert is_valid_gstin("") is True
    assert is_valid_gstin("INVALID123") is False

    # Exclusive 18% intra-state (Karnataka -> Karnataka): CGST 9% + SGST 9%
    exc = compute_order_gst_breakdown(
        lines=[{"line_total_inr": Decimal("100.00"), "gst_percent": Decimal("18.00"), "hsn_code": "3401"}],
        discount_inr=Decimal("0.00"),
        gst_enabled=True,
        price_mode="exclusive",
        business_state="Karnataka",
        customer_state="Karnataka",
    )
    assert exc["taxable_value_inr"] == Decimal("100.00")
    assert exc["cgst_inr"] == Decimal("9.00")
    assert exc["sgst_inr"] == Decimal("9.00")
    assert exc["igst_inr"] == Decimal("0.00")
    assert exc["total_gst_inr"] == Decimal("18.00")
    assert exc["gst_added_to_total_inr"] == Decimal("18.00")

    # Inclusive 18% inter-state (Karnataka -> Maharashtra): IGST extracted, not added again
    inc = compute_order_gst_breakdown(
        lines=[{"line_total_inr": Decimal("118.00"), "gst_percent": Decimal("18.00"), "hsn_code": "3401"}],
        discount_inr=Decimal("0.00"),
        gst_enabled=True,
        price_mode="inclusive",
        business_state="Karnataka",
        customer_state="Maharashtra",
    )
    assert inc["taxable_value_inr"] == Decimal("100.00")
    assert inc["igst_inr"] == Decimal("18.00")
    assert inc["cgst_inr"] == Decimal("0.00")
    assert inc["sgst_inr"] == Decimal("0.00")
    assert inc["gst_added_to_total_inr"] == Decimal("0.00")


def test_gst_settings_api_and_immutable_order_snapshot(client):
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    # Bad GSTIN rejected
    bad = client.patch("/api/v1/admin/settings", json={"gstin": "BADGST"})
    assert bad.status_code == 422

    # Enable GST 18% exclusive
    ok = client.patch(
        "/api/v1/admin/settings",
        json={
            "gst_enabled": True,
            "gstin": "29ABCDE1234F1Z5",
            "business_state": "Karnataka",
            "default_gst_percent": "18.00",
            "gst_price_mode": "exclusive",
            "invoice_prefix": "KO-GST",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["gst_enabled"] is True

    # Fetch first product and place a customer order
    prods = client.get("/api/v1/products").json()
    assert len(prods) >= 1
    prod_id = prods[0]["id"]
    unit_price = Decimal(str(prods[0]["effective_price_inr"]))

    _register_and_login_customer(client)
    assert client.post("/api/v1/cart/items", json={"product_id": prod_id, "quantity": 1}).status_code == 200
    order_resp = client.post(
        "/api/v1/checkout",
        json={
            "new_address": {
                "recipient_name": "GST Buyer",
                "mobile_number": "9876543210",
                "address_line1": "Manohar Layout",
                "city": "Shivamogga",
                "state": "Karnataka",
                "postal_code": "577204",
            },
            "payment_method": "cod",
        },
    )
    assert order_resp.status_code == 201
    order = order_resp.json()
    assert order["gst_enabled_snapshot"] is True
    assert order["gstin_snapshot"] == "29ABCDE1234F1Z5"
    assert order["invoice_number"].startswith("KO-GST-")
    expected_gst = (unit_price * Decimal("0.18")).quantize(Decimal("0.01"))
    assert Decimal(str(order["total_gst_inr"])) == expected_gst
    assert Decimal(str(order["cgst_inr"])) + Decimal(str(order["sgst_inr"])) == expected_gst
    assert Decimal(str(order["igst_inr"])) == Decimal("0.00")

    # Change store GST settings afterward -> historical order invoice MUST stay unchanged!
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    assert client.patch(
        "/api/v1/admin/settings",
        json={"gst_enabled": False, "default_gst_percent": "5.00", "gstin": "29ZZZZZ9999Z1Z9"},
    ).status_code == 200

    admin_order = client.get(f"/api/v1/admin/orders/{order['id']}").json()
    assert admin_order["gst_enabled_snapshot"] is True
    assert admin_order["gstin_snapshot"] == "29ABCDE1234F1Z5"
    assert Decimal(str(admin_order["total_gst_inr"])) == expected_gst

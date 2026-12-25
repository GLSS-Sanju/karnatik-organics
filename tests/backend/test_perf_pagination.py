"""Tests for 100k-scale SQL pagination headers, blind-index search, and LIKE wildcard escaping."""

from tests.backend.test_homepage_features import _login_admin


def test_products_pagination_and_wildcard_escape(client):
    res = client.get("/api/v1/products?page=1&page_size=2")
    assert res.status_code == 200
    assert len(res.json()) == 2
    assert int(res.headers["x-total-count"]) >= 5
    assert res.headers["x-page"] == "1"
    assert res.headers["x-page-size"] == "2"

    # '%' wildcard must be escaped literally and NOT match every product
    wild = client.get("/api/v1/products?search=%25")
    assert wild.status_code == 200
    assert wild.json() == []


def test_admin_customers_and_orders_pagination_and_blind_index_search(client):
    # Register a customer
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Scale Tester",
            "email": "scale_user@example.com",
            "mobile_number": "9876501234",
            "password": "StrongPassword!2026",
            "confirm_password": "StrongPassword!2026",
            "terms_accepted": True,
        },
    )
    assert reg.status_code == 201, reg.text
    client.post("/api/v1/auth/logout")

    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    cust_page = client.get("/api/v1/admin/customers?page=1&page_size=10")
    assert cust_page.status_code == 200
    assert int(cust_page.headers["x-total-count"]) >= 1
    assert cust_page.headers["x-page-size"] == "10"

    # Exact email blind-index lookup succeeds
    found = client.get("/api/v1/admin/customers?search=scale_user@example.com")
    assert found.status_code == 200
    assert len(found.json()) == 1
    assert found.json()[0]["email"] == "scale_user@example.com"

    # Exact mobile blind-index lookup succeeds
    found_mob = client.get("/api/v1/admin/customers?search=9876501234")
    assert found_mob.status_code == 200
    assert len(found_mob.json()) == 1

    # Partial non-email/non-mobile string does NOT full-table decrypt
    miss = client.get("/api/v1/admin/customers?search=Sca")
    assert miss.status_code == 200
    assert miss.json() == []

    # Admin orders pagination headers present
    ord_page = client.get("/api/v1/admin/orders?page=1&page_size=10")
    assert ord_page.status_code == 200
    assert "x-total-count" in {k.lower() for k in ord_page.headers.keys()}
    assert ord_page.headers["x-page-size"] == "10"

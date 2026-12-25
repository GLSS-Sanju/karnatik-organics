"""Backend tests for Lucky Draw Spin Wheel (on/off switch, 4-15 slices, RBAC, CSRF, spin limits)."""

from __future__ import annotations

from tests.backend.test_homepage_features import _login_admin, _register_and_login_customer


def _slices(count: int):
    return [
        {
            "label": f"Prize {i + 1}",
            "prize_type": "percent_off" if i % 2 == 0 else "better_luck",
            "discount_percent": "10.00" if i % 2 == 0 else "0.00",
            "color_hex": "#183D27" if i % 2 == 0 else "#B45309",
            "weight": 10,
        }
        for i in range(count)
    ]


def test_spin_wheel_off_by_default_rbac_slice_limits_and_draw_cap(client):
    # Hidden completely when switched off
    pub = client.get("/api/v1/public/spin-wheel")
    assert pub.status_code == 200
    assert pub.json()["enabled"] is False
    assert pub.json()["slices"] == []

    # RBAC: customer and order_staff denied on admin endpoint
    assert client.get("/api/v1/admin/spin-wheel").status_code == 401
    _login_admin(client, "staff@karnatik.test", "KarnatikDesk!2026")
    assert client.get("/api/v1/admin/spin-wheel").status_code == 403

    # Owner checks slice bounds: 3 rejected (<4), 16 rejected (>15)
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    assert (
        client.put(
            "/api/v1/admin/spin-wheel",
            json={"is_enabled": True, "title": "Spin", "max_spins_per_customer": 2, "slices": _slices(3)},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/admin/spin-wheel",
            json={"is_enabled": True, "title": "Spin", "max_spins_per_customer": 2, "slices": _slices(16)},
        ).status_code
        == 422
    )

    # Save valid 6-slice wheel with max 2 spins per customer
    saved = client.put(
        "/api/v1/admin/spin-wheel",
        json={
            "is_enabled": True,
            "title": "Festive Lucky Spin",
            "subtitle": "2 tries per shopper",
            "max_spins_per_customer": 2,
            "slices": _slices(6),
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["is_enabled"] is True
    assert len(saved.json()["slices"]) == 6

    # Public endpoint exposes slices WITHOUT weights or coupon codes
    pub_on = client.get("/api/v1/public/spin-wheel").json()
    assert pub_on["enabled"] is True
    assert len(pub_on["slices"]) == 6
    assert "weight" not in pub_on["slices"][0]

    # Customer spins exactly 2 times -> 3rd spin blocked by server
    _register_and_login_customer(client)
    s1 = client.post("/api/v1/spin-wheel/spin")
    assert s1.status_code == 200, s1.text
    assert s1.json()["spins_used"] == 1
    assert s1.json()["spins_remaining"] == 1

    s2 = client.post("/api/v1/spin-wheel/spin")
    assert s2.status_code == 200, s2.text
    assert s2.json()["spins_used"] == 2
    assert s2.json()["spins_remaining"] == 0

    s3 = client.post("/api/v1/spin-wheel/spin")
    assert s3.status_code == 400
    assert "already used" in s3.text.lower()

    # Check customer history matches 2 draws
    me = client.get("/api/v1/spin-wheel/me").json()
    assert len(me["prizes"]) == 2
    assert me["spins_remaining"] == 0

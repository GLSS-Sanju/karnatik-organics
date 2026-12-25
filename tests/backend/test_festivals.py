"""Backend tests for Festival Themes (24 seeded presets, CRUD, RBAC, CSRF, scheduling, uploads)."""

from __future__ import annotations

import io
import json
from datetime import timedelta
from pathlib import Path

from PIL import Image

from app.core.database import utcnow
from tests.backend.test_homepage_features import _login_admin, _register_and_login_customer


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (600, 240), (140, 30, 30)).save(buf, format="PNG")
    return buf.getvalue()


def test_seeded_24_festivals_and_inactive_by_default(client):
    # No festival active initially -> storefront returns null
    pub = client.get("/api/v1/public/active-festival")
    assert pub.status_code == 200
    assert pub.json() is None

    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    listed = client.get("/api/v1/admin/festivals")
    assert listed.status_code == 200, listed.text
    rows = listed.json()
    assert len(rows) == 24
    expected_slugs = {
        "sankranti",
        "pongal",
        "holi",
        "yugadi",
        "ram-navami",
        "akshaya-tritiya",
        "buddha-purnima",
        "krishna-janmashtami",
        "raksha-bandhan",
        "ganesh-chaturthi",
        "gowri-ganesha",
        "dasara",
        "sharada-puja",
        "gandhi-jayanti",
        "guru-nanak-jayanti",
        "deepavali",
        "karthika-deepa",
        "christmas",
        "independence-day",
        "republic-day",
        "eid-milad",
        "ramzan",
        "ambedkar-jayanti",
        "shivaratri",
    }
    assert expected_slugs.issubset({r["slug"] for r in rows})
    assert all(r["is_active"] is False for r in rows)


def test_festival_rbac_and_csrf_enforced(client):
    # Unauthenticated blocked
    assert client.get("/api/v1/admin/festivals").status_code == 401

    # Customer rejected on admin routes
    _register_and_login_customer(client)
    assert client.get("/api/v1/admin/festivals").status_code == 401

    # Staff without homepage.manage gets 403
    _login_admin(client, "staff@karnatik.test", "KarnatikDesk!2026")
    assert client.get("/api/v1/admin/festivals").status_code == 403

    # Owner missing CSRF gets 403 on mutation
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    saved_csrf = client.headers.pop("X-CSRF-Token", None)
    r = client.post(
        "/api/v1/admin/festivals",
        data={"payload": json.dumps({"name": "Custom Fest"})},
    )
    assert r.status_code == 403
    if saved_csrf:
        client.headers["X-CSRF-Token"] = saved_csrf


def test_festival_schedule_priority_validation_upload_and_cleanup(client, test_env):
    home_dir = Path(test_env["home_upload_dir"])
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    # Reject javascript: link & bad hex color
    bad_url = client.post(
        "/api/v1/admin/festivals",
        data={
            "payload": json.dumps(
                {
                    "name": "Bad Link Fest",
                    "offer_link": "javascript:alert(1)",
                }
            )
        },
    )
    assert bad_url.status_code == 422

    bad_hex = client.post(
        "/api/v1/admin/festivals",
        data={
            "payload": json.dumps(
                {
                    "name": "Bad Color Fest",
                    "primary_color": "red",
                }
            )
        },
    )
    assert bad_hex.status_code == 422

    # Reject inverted schedule dates
    now = utcnow()
    bad_dates = client.post(
        "/api/v1/admin/festivals",
        data={
            "payload": json.dumps(
                {
                    "name": "Inverted Dates",
                    "starts_at": (now + timedelta(days=5)).isoformat(),
                    "ends_at": (now - timedelta(days=1)).isoformat(),
                }
            )
        },
    )
    assert bad_dates.status_code == 400

    # Create active custom festival WITH WebP banner upload
    created = client.post(
        "/api/v1/admin/festivals",
        data={
            "payload": json.dumps(
                {
                    "name": "Winter Soap Gala",
                    "greeting_text": "<script>alert(1)</script>Happy Winter!",
                    "is_active": True,
                    "priority": 90,
                    "starts_at": (now - timedelta(hours=1)).isoformat(),
                    "ends_at": (now + timedelta(days=2)).isoformat(),
                    "effect_type": "snow",
                    "snow_pile_enabled": True,
                    "corner_art": "holly",
                    "offer_label": "Shop Gifts",
                    "offer_link": "/shop",
                }
            )
        },
        files={"banner_image": ("winter.png", _png_bytes(), "image/png")},
    )
    assert created.status_code == 201, created.text
    fest = created.json()
    assert fest["banner_image_path"].endswith(".webp")
    assert "<script>" not in fest["greeting_text"]
    banner_filename = fest["banner_image_path"].removeprefix("/media/home/banners/")
    assert (home_dir / "banners" / banner_filename).exists()

    # Public endpoint serves this live festival
    pub_live = client.get("/api/v1/public/active-festival")
    assert pub_live.status_code == 200
    assert pub_live.json()["slug"] == "winter-soap-gala"
    assert pub_live.json()["snow_pile_enabled"] is True

    # Toggle off -> storefront returns null again
    toggled = client.post(f"/api/v1/admin/festivals/{fest['id']}/toggle")
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False
    assert client.get("/api/v1/public/active-festival").json() is None

    # Re-enable with expired dates -> storefront still returns null
    expired = client.patch(
        f"/api/v1/admin/festivals/{fest['id']}",
        data={
            "payload": json.dumps(
                {
                    "is_active": True,
                    "starts_at": (now - timedelta(days=5)).isoformat(),
                    "ends_at": (now - timedelta(days=1)).isoformat(),
                }
            )
        },
    )
    assert expired.status_code == 200
    assert client.get("/api/v1/public/active-festival").json() is None

    # Delete removes banner file from disk
    deleted = client.delete(f"/api/v1/admin/festivals/{fest['id']}")
    assert deleted.status_code == 200
    assert not (home_dir / "banners" / banner_filename).exists()

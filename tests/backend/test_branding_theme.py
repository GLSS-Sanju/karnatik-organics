"""Branding, logo, independent favicon, OG image, and theme colour tests."""

import io
from PIL import Image

from tests.backend.test_homepage_features import _login_admin


def _make_png(color=(24, 61, 39)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGBA", (128, 128), (*color, 255))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_branding_rbac_and_csrf_enforced(client):
    assert client.post("/api/v1/admin/settings/branding/logo/restore").status_code == 401
    _login_admin(client, "staff@karnatik.test", "KarnatikDesk!2026")
    assert (
        client.patch(
            "/api/v1/admin/settings",
            json={"brand_primary_hex": "#2A4D3E"},
        ).status_code
        == 403
    )


def test_branding_theme_colours_logo_restore_and_independent_favicon(client):
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    # Invalid hex rejected
    bad_hex = client.patch(
        "/api/v1/admin/settings",
        json={"brand_primary_hex": "not-a-color"},
    )
    assert bad_hex.status_code == 422

    # Valid theme colour + tagline saved and publicly exposed
    ok = client.patch(
        "/api/v1/admin/settings",
        json={
            "tagline": "Pure handmade care from Karnataka.",
            "brand_primary_hex": "#7A3E2D",
            "brand_hover_hex": "#5E2E20",
        },
    )
    assert ok.status_code == 200
    pub = client.get("/api/v1/public/store-info").json()
    assert pub["brand_primary_hex"] == "#7A3E2D"
    assert pub["brand_hover_hex"] == "#5E2E20"
    assert pub["tagline"] == "Pure handmade care from Karnataka."

    # Upload first logo
    r1 = client.post(
        "/api/v1/admin/settings/branding/logo",
        files={"file": ("logo1.png", _make_png((122, 62, 45)), "image/png")},
    )
    assert r1.status_code == 200
    logo1 = r1.json()["logo_url"]
    assert logo1 and logo1.startswith("/media/home/branding/logo-") and logo1.endswith(".webp")
    assert r1.json()["favicon_url"] is None  # main logo NEVER changes favicon

    # Upload second logo -> previous_logo_url remembers logo1
    r2 = client.post(
        "/api/v1/admin/settings/branding/logo",
        files={"file": ("logo2.png", _make_png((30, 30, 90)), "image/png")},
    )
    assert r2.status_code == 200
    logo2 = r2.json()["logo_url"]
    assert logo2 != logo1
    assert r2.json()["previous_logo_url"] == logo1

    # Restore previous logo
    restored = client.post("/api/v1/admin/settings/branding/logo/restore")
    assert restored.status_code == 200
    assert restored.json()["logo_url"] == logo1

    # Upload independent favicon (never modifies logo_url)
    fav = client.post(
        "/api/v1/admin/settings/branding/favicon",
        files={"file": ("fav.png", _make_png((198, 166, 91)), "image/png")},
    )
    assert fav.status_code == 200
    assert fav.json()["favicon_url"].endswith(".png")
    assert fav.json()["logo_url"] == logo1

    # Reject bad file extension
    bad_file = client.post(
        "/api/v1/admin/settings/branding/logo",
        files={"file": ("evil.svg", b"<svg onload=alert(1)>", "image/svg+xml")},
    )
    assert bad_file.status_code == 400

    # Verify media endpoint serves branding image with nosniff
    media_resp = client.get(logo1)
    assert media_resp.status_code == 200
    assert media_resp.headers.get("x-content-type-options") == "nosniff"

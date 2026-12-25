"""Backend tests for Elementor-style Page Builder (RBAC, CSRF, draft/publish, XSS/URL checks, sitemap)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from app.core.database import get_session_factory, utcnow
from app.models.order import Coupon
from tests.backend.test_homepage_features import _login_admin, _register_and_login_customer


def test_pages_rbac_and_csrf_enforced(client):
    assert client.get("/api/v1/admin/pages").status_code == 401
    _register_and_login_customer(client)
    assert client.get("/api/v1/admin/pages").status_code == 401

    _login_admin(client, "staff@karnatik.test", "KarnatikDesk!2026")
    assert client.get("/api/v1/admin/pages").status_code == 403

    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    saved = client.headers.pop("X-CSRF-Token", None)
    r = client.post("/api/v1/admin/pages", json={"title": "Test", "slug": "test-page", "blocks": []})
    assert r.status_code == 403
    if saved:
        client.headers["X-CSRF-Token"] = saved


def test_pages_validation_draft_publish_menu_coupon_and_sitemap(client):
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    # Reserved slug rejected
    bad_slug = client.post(
        "/api/v1/admin/pages",
        json={"title": "Admin Fake", "slug": "admin", "blocks": []},
    )
    assert bad_slug.status_code == 422

    # javascript: URL rejected inside block
    bad_link = client.post(
        "/api/v1/admin/pages",
        json={
            "title": "Bad Link",
            "slug": "bad-link-page",
            "blocks": [
                {
                    "type": "heading_text",
                    "heading": "Hi",
                    "body": "Test",
                    "button_label": "Click",
                    "button_link": "javascript:alert(1)",
                }
            ],
        },
    )
    assert bad_link.status_code == 422

    # Create expired coupon for offer_strip auto-hide verification
    db = get_session_factory()()
    try:
        expired_coupon = Coupon(
            code="OLDEXPIRED",
            description="Expired promo",
            discount_mode="fixed",
            discount_percent=Decimal("10.00"),
            valid_from=utcnow() - timedelta(days=10),
            valid_until=utcnow() - timedelta(days=1),
            is_active=True,
        )
        db.add(expired_coupon)
        db.commit()
        expired_id = str(expired_coupon.id)
    finally:
        db.close()

    # Create draft page containing script text + expired coupon offer_strip + FAQ
    created = client.post(
        "/api/v1/admin/pages",
        json={
            "title": "Deepavali Gift Guide",
            "slug": "deepavali-gifts",
            "show_in_menu": True,
            "menu_label": "Gifts",
            "menu_order": 5,
            "seo_title": "Deepavali Gift Boxes | Karnatik Organics",
            "seo_description": "Curated handmade soap gift sets.",
            "blocks": [
                {
                    "type": "heading_text",
                    "heading": "<script>alert(1)</script>Festive Gifts",
                    "body": "Celebrate with natural soaps.",
                },
                {
                    "type": "offer_strip",
                    "heading": "Expired Offer",
                    "highlight_text": "Should be hidden publicly",
                    "coupon_id": expired_id,
                },
                {
                    "type": "faq",
                    "heading": "Gift FAQs",
                    "items": [{"question": "Gift wrapped?", "answer": "Yes, eco craft box."}],
                },
            ],
        },
    )
    assert created.status_code == 201, created.text
    page = created.json()
    assert page["status"] == "draft"
    assert "<script>" not in page["blocks"][0]["heading"]

    # Draft is NOT accessible publicly and NOT in menu/sitemap
    assert client.get("/api/v1/public/pages/deepavali-gifts").status_code == 404
    assert client.get("/api/v1/public/pages/menu").json() == []
    assert "/p/deepavali-gifts" not in client.get("/api/v1/seo/sitemap.xml").text

    # Admin preview works for drafts
    prev = client.get(f"/api/v1/admin/pages/{page['id']}/preview")
    assert prev.status_code == 200
    assert prev.json()["is_preview"] is True

    # Publish -> live publicly, in menu, in sitemap, and expired offer_strip automatically hidden!
    pub = client.post(f"/api/v1/admin/pages/{page['id']}/publish")
    assert pub.status_code == 200
    assert pub.json()["status"] == "published"

    live = client.get("/api/v1/public/pages/deepavali-gifts")
    assert live.status_code == 200
    live_blocks = live.json()["blocks"]
    assert all(b["type"] != "offer_strip" for b in live_blocks)
    assert any(b["type"] == "faq" for b in live_blocks)

    menu = client.get("/api/v1/public/pages/menu").json()
    assert menu == [{"slug": "deepavali-gifts", "label": "Gifts", "menu_order": 5}]
    assert "/p/deepavali-gifts" in client.get("/api/v1/seo/sitemap.xml").text

    # Duplicate creates independent draft
    dup = client.post(f"/api/v1/admin/pages/{page['id']}/duplicate")
    assert dup.status_code == 201
    assert dup.json()["status"] == "draft"

    # Unpublish removes from public & menu
    unpub = client.post(f"/api/v1/admin/pages/{page['id']}/unpublish")
    assert unpub.status_code == 200
    assert client.get("/api/v1/public/pages/deepavali-gifts").status_code == 404

    # Cleanup delete
    assert client.delete(f"/api/v1/admin/pages/{page['id']}").status_code == 200

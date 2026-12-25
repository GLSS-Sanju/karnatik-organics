"""Backend tests for homepage banner slider, scrolling ticker, video row, media safety, and RBAC."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from sqlalchemy import select

from app.core.database import get_session_factory
from app.models.homepage import HomeBanner, HomeVideo
from app.models.operations import AuditLog
from app.models.order import Coupon
from app.models.product import Product
from app.services.media_service import process_video_item


def _make_image_bytes(fmt: str = "PNG", size=(640, 360), color=(40, 120, 70)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_fake_mp4_bytes() -> bytes:
    # Minimal ISO BMFF header with valid 'ftyp' box magic bytes
    return b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41" + (b"\x00" * 128)


def _login_admin(client, email: str, password: str) -> None:
    res = client.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text


def _register_and_login_customer(client) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Buyer",
            "email": "buyer@example.com",
            "mobile_number": "9876543210",
            "password": "StrongShopper!2026",
            "confirm_password": "StrongShopper!2026",
            "terms_accepted": True,
        },
    )
    assert res.status_code == 201, res.text


def test_admin_homepage_rbac_csrf_and_customer_isolation(client):
    # Unauthenticated -> 401
    assert client.get("/api/v1/admin/home-banners").status_code == 401
    assert client.get("/api/v1/admin/ticker").status_code == 401
    assert client.get("/api/v1/admin/home-videos").status_code == 401

    # Customer session cannot access admin homepage endpoints -> 401
    _register_and_login_customer(client)
    assert client.get("/api/v1/admin/home-banners").status_code == 401
    assert client.get("/api/v1/admin/homepage-settings").status_code == 401
    client.post("/api/v1/auth/logout")

    # Staff (order_staff) lacks homepage.manage -> 403
    _login_admin(client, "staff@karnatik.test", "KarnatikDesk!2026")
    assert client.get("/api/v1/admin/home-banners").status_code == 403
    assert client.get("/api/v1/admin/ticker").status_code == 403
    assert client.get("/api/v1/admin/home-videos").status_code == 403
    assert client.patch("/api/v1/admin/homepage-settings", json={"home_banners_enabled": False}).status_code == 403
    client.post("/api/v1/admin/auth/logout")

    # Super admin CSRF enforcement on mutations
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    saved_csrf = client.headers.pop("X-CSRF-Token", None)
    res = client.patch("/api/v1/admin/homepage-settings", json={"home_banners_enabled": False})
    assert res.status_code == 403
    if saved_csrf:
        client.headers["X-CSRF-Token"] = saved_csrf


def test_banner_crud_media_conversion_schedule_reorder_and_switch(client, test_env):
    home_dir = Path(test_env["home_upload_dir"])
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    # Reject bad file type
    bad = client.post(
        "/api/v1/admin/home-banners",
        data={"title": "Bad"},
        files={"desktop_image": ("malware.exe", b"MZ\x90\x00notanimage", "application/octet-stream")},
    )
    assert bad.status_code == 400

    # Reject unsafe URL scheme
    unsafe_url = client.post(
        "/api/v1/admin/home-banners",
        data={"title": "XSS", "button_link": "javascript:alert(1)"},
        files={"desktop_image": ("ok.png", _make_image_bytes(), "image/png")},
    )
    assert unsafe_url.status_code == 400

    # Verify real HEIC/HEIF upload converts cleanly to WebP (via pillow-heif)
    import pillow_heif

    pillow_heif.register_heif_opener()
    heic_buf = io.BytesIO()
    Image.new("RGB", (800, 400), (90, 140, 80)).save(heic_buf, format="HEIF")
    r_heic = client.post(
        "/api/v1/admin/home-banners",
        data={"title": "HEIC Banner", "is_active": "true"},
        files={"desktop_image": ("iphone.heic", heic_buf.getvalue(), "image/heic")},
    )
    assert r_heic.status_code == 201, r_heic.text
    assert r_heic.json()["desktop_image_path"].endswith(".webp")
    # Clean up HEIC test banner before remaining assertions
    assert client.delete(f"/api/v1/admin/home-banners/{r_heic.json()['id']}").status_code == 200

    # Create active banner (auto-converts PNG -> desktop & mobile WebP)
    png_bytes = _make_image_bytes("PNG", (1200, 600))
    r1 = client.post(
        "/api/v1/admin/home-banners",
        data={
            "title": "Deepavali Collection",
            "heading": "Pure Botanical Festive Glow",
            "subtext": "Small-batch handmade gift sets",
            "button_label": "Shop Now",
            "button_link": "/shop",
            "is_active": "true",
        },
        files={"desktop_image": ("hero1.png", png_bytes, "image/png")},
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    assert b1["desktop_image_path"].endswith(".webp")
    assert b1["mobile_image_path"].endswith("_mobile.webp")

    # Create inactive banner
    r2 = client.post(
        "/api/v1/admin/home-banners",
        data={"title": "Hidden Banner", "is_active": "false"},
        files={"desktop_image": ("hero2.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert r2.status_code == 201
    b2 = r2.json()

    # Create future-scheduled banner
    future = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    r3 = client.post(
        "/api/v1/admin/home-banners",
        data={"title": "Future Banner", "is_active": "true", "starts_at": future},
        files={"desktop_image": ("hero3.png", _make_image_bytes(), "image/png")},
    )
    assert r3.status_code == 201
    b3 = r3.json()

    # Public endpoint returns ONLY active, in-schedule banner with short Cache-Control
    pub = client.get("/api/v1/public/home-banners")
    assert pub.status_code == 200
    assert "max-age=" in pub.headers.get("cache-control", "")
    pub_data = pub.json()
    assert pub_data["enabled"] is True
    assert [x["id"] for x in pub_data["items"]] == [b1["id"]]

    # Serve converted WebP image via dev media route with nosniff header
    img_resp = client.get(b1["desktop_image_path"])
    assert img_resp.status_code == 200
    assert img_resp.headers.get("x-content-type-options") == "nosniff"
    assert img_resp.headers.get("content-type") == "image/webp"

    # Edit banner metadata (PATCH multipart)
    edited = client.patch(
        f"/api/v1/admin/home-banners/{b1['id']}",
        data={"title": "Deepavali Updated", "heading": "Updated Festive Glow", "is_active": "true"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["title"] == "Deepavali Updated"
    assert edited.json()["heading"] == "Updated Festive Glow"

    # Toggle b2 active and reorder [b2, b1]
    assert client.post(f"/api/v1/admin/home-banners/{b2['id']}/toggle", json={"is_active": True}).status_code == 200
    reord = client.post("/api/v1/admin/home-banners/reorder", json={"item_ids": [b2["id"], b1["id"], b3["id"]]})
    assert reord.status_code == 200
    pub2 = client.get("/api/v1/public/home-banners").json()
    assert [x["id"] for x in pub2["items"]] == [b2["id"], b1["id"]]

    # Section switch OFF hides publicly without deleting data
    sw = client.patch("/api/v1/admin/homepage-settings", json={"home_banners_enabled": False})
    assert sw.status_code == 200
    pub_off = client.get("/api/v1/public/home-banners").json()
    assert pub_off["enabled"] is False
    assert pub_off["items"] == []
    assert len(client.get("/api/v1/admin/home-banners").json()) == 3

    # Delete removes DB row and files from disk
    desktop_file = home_dir / "banners" / Path(b1["desktop_image_path"]).name
    assert desktop_file.exists()
    del_res = client.delete(f"/api/v1/admin/home-banners/{b1['id']}")
    assert del_res.status_code == 200
    assert all(x["id"] != b1["id"] for x in client.get("/api/v1/admin/home-banners").json())
    assert not desktop_file.exists()

    # Audit logs recorded
    db = get_session_factory()()
    try:
        actions = {a.action for a in db.execute(select(AuditLog)).scalars().all()}
        assert "homepage.banner_create" in actions
        assert "homepage.banner_toggle" in actions
        assert "homepage.banner_reorder" in actions
        assert "homepage.banner_delete" in actions
        assert "homepage.settings_update" in actions
    finally:
        db.close()


def test_ticker_items_and_coupon_auto_hiding(client):
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    db = get_session_factory()()
    try:
        product = db.execute(select(Product)).scalars().first()
        assert product is not None
        now = datetime.now(timezone.utc)
        live_coupon = Coupon(
            code="LIVE15",
            description="Live festive offer",
            discount_mode="fixed",
            discount_percent=Decimal("15.00"),
            is_active=True,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=7),
            max_redemptions=10,
            redemptions_count=2,
        )
        expired_coupon = Coupon(
            code="EXPIRED10",
            description="Expired coupon",
            discount_mode="fixed",
            discount_percent=Decimal("10.00"),
            is_active=True,
            valid_from=now - timedelta(days=10),
            valid_until=now - timedelta(days=1),
        )
        inactive_coupon = Coupon(
            code="OFF20",
            description="Inactive coupon",
            discount_mode="fixed",
            discount_percent=Decimal("20.00"),
            is_active=False,
            valid_from=now - timedelta(days=1),
        )
        full_coupon = Coupon(
            code="FULL25",
            description="No slots left",
            discount_mode="fixed",
            discount_percent=Decimal("25.00"),
            is_active=True,
            valid_from=now - timedelta(days=1),
            max_redemptions=5,
            redemptions_count=5,
        )
        db.add_all([live_coupon, expired_coupon, inactive_coupon, full_coupon])
        db.commit()
        product_id = str(product.id)
        live_cid = str(live_coupon.id)
        expired_cid = str(expired_coupon.id)
        inactive_cid = str(inactive_coupon.id)
        full_cid = str(full_coupon.id)
    finally:
        db.close()

    # Create ticker items
    assert client.post("/api/v1/admin/ticker", json={"item_type": "text", "label": "Free shipping above ₹799"}).status_code == 201
    assert client.post("/api/v1/admin/ticker", json={"item_type": "product", "product_id": product_id}).status_code == 201
    assert client.post("/api/v1/admin/ticker", json={"item_type": "offer", "label": "Deepavali Offer", "link_url": "/shop"}).status_code == 201
    assert client.post("/api/v1/admin/ticker", json={"item_type": "coupon", "coupon_id": live_cid}).status_code == 201
    assert client.post("/api/v1/admin/ticker", json={"item_type": "coupon", "coupon_id": expired_cid}).status_code == 201
    assert client.post("/api/v1/admin/ticker", json={"item_type": "coupon", "coupon_id": inactive_cid}).status_code == 201
    assert client.post("/api/v1/admin/ticker", json={"item_type": "coupon", "coupon_id": full_cid}).status_code == 201
    assert client.post("/api/v1/admin/ticker", json={"item_type": "text", "label": "Hidden text", "is_active": False}).status_code == 201

    pub = client.get("/api/v1/public/ticker")
    assert pub.status_code == 200
    assert "max-age=" in pub.headers.get("cache-control", "")
    items = pub.json()["items"]
    coupon_items = [i for i in items if i["item_type"] == "coupon"]
    assert len(coupon_items) == 1
    assert coupon_items[0]["coupon_code"] is None
    assert coupon_items[0]["discount_label"] == "15% OFF"
    assert "LIVE15" not in coupon_items[0]["text"]
    texts = [i["text"] for i in items]
    assert "Free shipping above ₹799" in texts
    assert "Deepavali Offer" in texts
    assert "Hidden text" not in texts


def test_video_upload_validation_mock_conversion_retry_and_cleanup(client, test_env):
    home_dir = Path(test_env["home_upload_dir"])
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    # Reject wrong extension
    bad_ext = client.post(
        "/api/v1/admin/home-videos",
        data={"title": "Bad ext"},
        files={"video": ("script.sh", b"#!/bin/sh\necho hi", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Reject spoofed mp4 extension with invalid magic bytes
    bad_magic = client.post(
        "/api/v1/admin/home-videos",
        data={"title": "Spoofed"},
        files={"video": ("fake.mp4", b"NOT_A_REAL_VIDEO_HEADER_12345", "video/mp4")},
    )
    assert bad_magic.status_code == 400

    # Prevent background thread race; run conversion deterministically
    with patch("app.api.v1.admin.homepage.enqueue_video_conversion") as mock_enqueue:
        res = client.post(
            "/api/v1/admin/home-videos",
            data={"title": "Lavender Pour", "is_active": "true"},
            files={"video": ("pour.mp4", _make_fake_mp4_bytes(), "video/mp4")},
        )
        assert res.status_code == 201, res.text
        vid = res.json()
        assert vid["processing_status"] == "uploading"
        assert mock_enqueue.call_count == 1

    # Not yet ready -> MUST NOT appear on public endpoint
    pub_before = client.get("/api/v1/public/home-videos").json()
    assert pub_before["items"] == []

    # Simulate failed conversion
    import uuid

    vid_uuid = uuid.UUID(vid["id"])
    with patch(
        "app.services.media_service.run_ffmpeg_conversion",
        side_effect=RuntimeError("FFmpeg not installed"),
    ):
        process_video_item(vid_uuid)

    failed_row = next(v for v in client.get("/api/v1/admin/home-videos").json() if v["id"] == vid["id"])
    assert failed_row["processing_status"] == "failed"
    assert "FFmpeg" in (failed_row["processing_error"] or "")

    # Retry succeeds via mocked FFmpeg output files
    def _fake_convert(source_file, *, home_upload_dir, need_poster):
        vdir = home_upload_dir / "videos"
        pdir = home_upload_dir / "posters"
        vdir.mkdir(parents=True, exist_ok=True)
        pdir.mkdir(parents=True, exist_ok=True)
        (vdir / "conv1.webm").write_bytes(b"WEBM")
        (vdir / "conv1.mp4").write_bytes(b"MP4")
        (pdir / "conv1.webp").write_bytes(b"WEBP")
        return "/media/home/videos/conv1.webm", "/media/home/videos/conv1.mp4", "/media/home/posters/conv1.webp", 12.5

    with patch("app.api.v1.admin.homepage.enqueue_video_conversion"):
        retry_res = client.post(f"/api/v1/admin/home-videos/{vid['id']}/retry")
        assert retry_res.status_code == 200
        assert retry_res.json()["processing_status"] == "uploading"

    with patch("app.services.media_service.run_ffmpeg_conversion", side_effect=_fake_convert):
        process_video_item(vid_uuid)

    pub_ready = client.get("/api/v1/public/home-videos")
    assert pub_ready.status_code == 200
    ready_items = pub_ready.json()["items"]
    assert len(ready_items) == 1
    assert ready_items[0]["webm_path"] == "/media/home/videos/conv1.webm"

    # Original staged source deleted after successful conversion
    db = get_session_factory()()
    try:
        orm_v = db.get(HomeVideo, vid_uuid)
        assert orm_v is not None and orm_v.source_path is None
    finally:
        db.close()

    # Delete removes converted files from disk
    assert client.delete(f"/api/v1/admin/home-videos/{vid['id']}").status_code == 200
    assert not (home_dir / "videos" / "conv1.webm").exists()
    assert not (home_dir / "videos" / "conv1.mp4").exists()
    assert not (home_dir / "posters" / "conv1.webp").exists()

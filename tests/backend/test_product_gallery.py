"""Backend tests for product photo gallery (max 20, replace, HEIC) and labeled video gallery (max 20)."""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from sqlalchemy import select

from app.core.database import get_session_factory
from app.models.product import Product
from app.services.media_service import process_product_video_item
from tests.backend.test_homepage_features import _login_admin


def _img_bytes(fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (400, 400), (60, 130, 80)).save(buf, format=fmt)
    return buf.getvalue()


def _fake_mp4_bytes() -> bytes:
    return b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41" + (b"\x00" * 128)


def test_product_photo_limit_20_replace_and_heic(client, test_env):
    upload_dir = Path(test_env["upload_dir"])
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    db = get_session_factory()()
    try:
        prod = db.execute(select(Product)).scalars().first()
        assert prod is not None
        prod_id = str(prod.id)
        existing_count = len(prod.images)
    finally:
        db.close()

    uploaded = []
    for i in range(20 - existing_count):
        r = client.post(
            f"/api/v1/admin/products/{prod_id}/images",
            files={"file": (f"p{i}.png", _img_bytes("PNG"), "image/png")},
        )
        assert r.status_code == 201, r.text
        uploaded.append(r.json())

    # 21st photo MUST be rejected
    overflow = client.post(
        f"/api/v1/admin/products/{prod_id}/images",
        files={"file": ("extra.png", _img_bytes("PNG"), "image/png")},
    )
    assert overflow.status_code == 400
    assert "20" in overflow.text

    # Replace an existing photo with HEIC while at the 20-photo cap
    import pillow_heif

    pillow_heif.register_heif_opener()
    heic_buf = io.BytesIO()
    Image.new("RGB", (500, 500), (120, 60, 90)).save(heic_buf, format="HEIF")
    target = uploaded[0]
    old_filename = target["file_path"].removeprefix("/media/products/")
    assert (upload_dir / old_filename).exists()

    rep = client.put(
        f"/api/v1/admin/products/{prod_id}/images/{target['id']}/replace",
        files={"file": ("swap.heic", heic_buf.getvalue(), "image/heic")},
        data={"alt_text": "Replaced HEIC angle"},
    )
    assert rep.status_code == 200, rep.text
    rep_json = rep.json()
    assert rep_json["file_path"].endswith(".webp")
    assert rep_json["file_path"] != target["file_path"]
    assert rep_json["alt_text"] == "Replaced HEIC angle"
    assert rep_json["display_order"] == target["display_order"]
    assert rep_json["is_primary"] == target["is_primary"]

    new_filename = rep_json["file_path"].removeprefix("/media/products/")
    assert (upload_dir / new_filename).exists()
    assert not (upload_dir / old_filename).exists()


def test_product_videos_limit_20_labels_public_ready_only_and_cleanup(client, test_env):
    home_dir = Path(test_env["home_upload_dir"])
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")
    db = get_session_factory()()
    try:
        prod = db.execute(select(Product)).scalars().first()
        assert prod is not None
        prod_id = str(prod.id)
        prod_slug = prod.slug
    finally:
        db.close()

    # Invalid label rejected
    bad_label = client.post(
        f"/api/v1/admin/products/{prod_id}/videos",
        data={"title": "Clip", "label": "invalid_label"},
        files={"video": ("a.mp4", _fake_mp4_bytes(), "video/mp4")},
    )
    assert bad_label.status_code == 400

    # Upload 20 valid videos cycling through allowed labels
    labels = ("features", "packaging", "how_its_made")
    vid_ids = []
    with patch("app.api.v1.admin.products.enqueue_video_conversion"):
        for idx in range(20):
            lbl = labels[idx % len(labels)]
            r = client.post(
                f"/api/v1/admin/products/{prod_id}/videos",
                data={"title": f"Video {idx + 1}", "label": lbl},
                files={"video": (f"v{idx + 1}.mp4", _fake_mp4_bytes(), "video/mp4")},
            )
            assert r.status_code == 201, r.text
            vid_ids.append(r.json()["id"])

        # 21st video MUST be rejected
        overflow = client.post(
            f"/api/v1/admin/products/{prod_id}/videos",
            data={"title": "Too many", "label": "features"},
            files={"video": ("overflow.mp4", _fake_mp4_bytes(), "video/mp4")},
        )
        assert overflow.status_code == 400
        assert "20" in overflow.text

    # Before conversion finishes, public product detail returns ZERO videos
    pub_before = client.get(f"/api/v1/products/{prod_slug}").json()
    assert pub_before["videos"] == []

    # Mark first video ready via mocked FFmpeg output
    def _fake_convert(source_file, *, home_upload_dir, need_poster):
        vdir = home_upload_dir / "videos"
        pdir = home_upload_dir / "posters"
        vdir.mkdir(parents=True, exist_ok=True)
        pdir.mkdir(parents=True, exist_ok=True)
        (vdir / "pv1.webm").write_bytes(b"WEBM")
        (vdir / "pv1.mp4").write_bytes(b"MP4")
        (pdir / "pv1.webp").write_bytes(b"WEBP")
        return "/media/home/videos/pv1.webm", "/media/home/videos/pv1.mp4", "/media/home/posters/pv1.webp", 8.5

    with patch("app.services.media_service.run_ffmpeg_conversion", side_effect=_fake_convert):
        process_product_video_item(uuid.UUID(vid_ids[0]))

    pub_after = client.get(f"/api/v1/products/{prod_slug}").json()
    assert len(pub_after["videos"]) == 1
    assert pub_after["videos"][0]["label"] == "features"

    # Reorder all 20 videos
    reord = client.patch(
        f"/api/v1/admin/products/{prod_id}/videos/reorder",
        json={"video_ids": list(reversed(vid_ids))},
    )
    assert reord.status_code == 200, reord.text
    assert [v["id"] for v in reord.json()] == list(reversed(vid_ids))

    # Delete ready video -> files removed from disk
    assert client.delete(f"/api/v1/admin/products/{prod_id}/videos/{vid_ids[0]}").status_code == 200
    assert not (home_dir / "videos" / "pv1.webm").exists()
    assert not (home_dir / "videos" / "pv1.mp4").exists()
    assert not (home_dir / "posters" / "pv1.webp").exists()

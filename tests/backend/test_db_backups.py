"""Tests for automated monthly database backup service, RBAC lockdown, download & SMTP delivery."""

from __future__ import annotations

import gzip
import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.core.database import get_session_factory
from app.main import create_app
from app.services import backup_service
from app.services.backup_service import (
    MAX_EMAIL_ATTACHMENT_BYTES,
    create_database_backup,
    run_scheduled_backup_if_due,
    safe_backup_path,
)
from tests.backend.conftest import get_new_client


def _login(app, email: str, password: str):
    tc = get_new_client(app)
    res = tc.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return tc


def _register_and_login(app, email: str, password: str = "StrongUser@2026"):
    tc = get_new_client(app)
    res = tc.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Backup Tester",
            "email": email,
            "mobile_number": "9876543210",
            "password": password,
            "confirm_password": password,
            "terms_accepted": True,
        },
    )
    assert res.status_code == 201, res.text
    return tc


def _configure_temp_backup_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    backup_dir = tmp_path / "backups"
    monkeypatch.setenv("BACKUP_DIR", str(backup_dir))
    return backup_dir


def test_backup_endpoints_restricted_to_super_admin(test_env, monkeypatch, tmp_path):
    _configure_temp_backup_dir(monkeypatch, tmp_path)
    app = create_app()

    # Unauthenticated
    anon = get_new_client(app)
    assert anon.get("/api/v1/admin/backups").status_code == 401
    assert anon.get("/api/v1/admin/backups/settings").status_code == 401

    # Customer blocked
    cust = _register_and_login(app, "backup-cust@example.com")
    assert cust.get("/api/v1/admin/backups").status_code in (401, 403)

    # Non-super-admin (order_staff) blocked
    staff = _login(app, "staff@karnatik.test", "KarnatikDesk!2026")
    assert staff.get("/api/v1/admin/backups").status_code == 403
    assert staff.get("/api/v1/admin/backups/settings").status_code == 403
    assert staff.post("/api/v1/admin/backups/run", json={"send_email": False}).status_code == 403


def test_path_traversal_rejected():
    for bad in ("../secret.txt", "..\\secret.txt", "/etc/passwd", "sub/backup.sql.gz", ""):
        with pytest.raises(ValueError):
            safe_backup_path(bad)


def test_manual_backup_download_checksum_and_retention(test_env, monkeypatch, tmp_path):
    backup_dir = _configure_temp_backup_dir(monkeypatch, tmp_path)
    sent_emails = []

    def fake_send_email(to_email, subject, body_text, attachments=None, timeout_seconds=10):
        sent_emails.append(
            {
                "to": to_email,
                "subject": subject,
                "body": body_text,
                "attachments": attachments,
            }
        )
        return {"delivered": True, "reason": "sent"}

    monkeypatch.setattr(backup_service, "send_email_if_configured", fake_send_email)

    app = create_app()
    super_adm = _login(app, "owner@karnatik.test", "KarnatikBoss!2026")

    # Invalid day / retention / email rejected
    bad_cfg = super_adm.patch(
        "/api/v1/admin/backups/settings",
        json={
            "backup_enabled": True,
            "backup_day_of_month": 31,
            "backup_recipient_email": "not-an-email",
            "backup_retention_count": 0,
        },
    )
    assert bad_cfg.status_code == 422

    # Valid config (keep latest 2 archives)
    ok_cfg = super_adm.patch(
        "/api/v1/admin/backups/settings",
        json={
            "backup_enabled": True,
            "backup_day_of_month": 1,
            "backup_recipient_email": "owner@karnatikorganics.com",
            "backup_retention_count": 2,
        },
    )
    assert ok_cfg.status_code == 200
    assert ok_cfg.json()["backup_retention_count"] == 2

    # Trigger manual backup with email attachment
    r1 = super_adm.post("/api/v1/admin/backups/run", json={"send_email": True})
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    assert b1["status"] == "completed"
    assert b1["file_size_bytes"] > 0
    assert b1["email_sent"] is True
    assert b1["email_note"] == "attached"
    assert len(sent_emails) == 1
    assert sent_emails[0]["attachments"] is not None
    assert sent_emails[0]["attachments"][0][0] == b1["filename"]

    # Download endpoint streams valid gzip matching SHA-256 with hardened headers
    dl = super_adm.get(f"/api/v1/admin/backups/{b1['id']}/download")
    assert dl.status_code == 200
    assert dl.headers.get("x-content-type-options") == "nosniff"
    assert "no-store" in dl.headers.get("cache-control", "")
    assert "attachment" in dl.headers.get("content-disposition", "")
    assert hashlib.sha256(dl.content).hexdigest() == b1["sha256_checksum"]
    decompressed = gzip.decompress(dl.content).decode("utf-8")
    assert "CREATE TABLE" in decompressed

    # Create 2 more backups to verify retention=2 prunes the oldest archive
    r2 = super_adm.post("/api/v1/admin/backups/run", json={"send_email": False})
    r3 = super_adm.post("/api/v1/admin/backups/run", json={"send_email": False})
    assert r2.status_code == 201
    assert r3.status_code == 201

    listing = super_adm.get("/api/v1/admin/backups").json()
    assert len(listing) == 2
    assert not (backup_dir / b1["filename"]).exists()

    # Manual delete works and removes disk file
    b3_id = r3.json()["id"]
    b3_file = r3.json()["filename"]
    del_res = super_adm.delete(f"/api/v1/admin/backups/{b3_id}")
    assert del_res.status_code == 200
    assert not (backup_dir / b3_file).exists()


def test_large_backup_email_falls_back_to_summary_only(test_env, monkeypatch, tmp_path):
    _configure_temp_backup_dir(monkeypatch, tmp_path)
    sent = []

    def fake_send(to_email, subject, body_text, attachments=None, timeout_seconds=10):
        sent.append({"attachments": attachments, "body": body_text})
        return {"delivered": True, "reason": "sent"}

    monkeypatch.setattr(backup_service, "send_email_if_configured", fake_send)
    monkeypatch.setattr(backup_service, "MAX_EMAIL_ATTACHMENT_BYTES", 10)

    db = get_session_factory()()
    try:
        run = create_database_backup(
            db,
            trigger_type="manual",
            send_email=True,
            recipient_override="owner@karnatikorganics.com",
        )
        assert run.status == "completed"
        assert run.file_size_bytes > 10
        assert run.email_sent is True
        assert run.email_note == "summary_only_large_file"
        assert sent[0]["attachments"] is None
        assert "exceeds Gmail attachment limit" in sent[0]["body"]
    finally:
        db.close()
        assert MAX_EMAIL_ATTACHMENT_BYTES > 1024


def test_scheduled_monthly_backup_runs_once_per_month(test_env, monkeypatch, tmp_path):
    _configure_temp_backup_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(
        backup_service,
        "send_email_if_configured",
        lambda *a, **kw: {"delivered": True, "reason": "sent"},
    )

    app = create_app()
    super_adm = _login(app, "owner@karnatik.test", "KarnatikBoss!2026")
    super_adm.patch(
        "/api/v1/admin/backups/settings",
        json={
            "backup_enabled": True,
            "backup_day_of_month": 5,
            "backup_recipient_email": "owner@karnatikorganics.com",
            "backup_retention_count": 6,
        },
    )

    db = get_session_factory()()
    try:
        # Before day 5 -> not due
        assert run_scheduled_backup_if_due(db, now=datetime(2026, 12, 4, tzinfo=timezone.utc)) is None
        # On/after day 5 -> runs once
        first = run_scheduled_backup_if_due(db, now=datetime(2026, 12, 6, tzinfo=timezone.utc))
        assert first is not None and first.status == "completed" and first.trigger_type == "scheduled"
        # Same month -> skipped
        second = run_scheduled_backup_if_due(db, now=datetime(2026, 12, 20, tzinfo=timezone.utc))
        assert second is None
    finally:
        db.close()

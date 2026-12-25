"""Security hardening tests: mandatory admin 2FA gate, PII-free email logs, and image bomb guard."""

import logging

from PIL import Image

from app.core.config import get_settings
from app.core.email import send_email_if_configured
from app.core import storage
from app.services import media_service
from tests.backend.test_homepage_features import _login_admin


def test_mandatory_admin_2fa_blocks_ops_until_enrolled(client, monkeypatch):
    monkeypatch.setenv("REQUIRE_ADMIN_2FA", "true")
    get_settings.cache_clear()
    try:
        _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

        # Operational admin endpoint blocked until 2FA enabled
        blocked = client.get("/api/v1/admin/products")
        assert blocked.status_code == 403
        assert "2FA" in blocked.json()["error"]["message"]

        # Enrollment endpoints remain reachable
        assert client.get("/api/v1/admin/auth/me").status_code == 200
        setup = client.post("/api/v1/admin/auth/totp/setup")
        assert setup.status_code == 200
        secret = setup.json()["secret"]

        import pyotp

        code = pyotp.TOTP(secret).now()
        verify = client.post("/api/v1/admin/auth/totp/verify", json={"code": code})
        assert verify.status_code == 200

        # Now operational endpoints succeed
        allowed = client.get("/api/v1/admin/products")
        assert allowed.status_code == 200
    finally:
        monkeypatch.delenv("REQUIRE_ADMIN_2FA", raising=False)
        get_settings.cache_clear()


def test_email_helper_never_logs_recipient_pii(caplog, monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "")
    get_settings.cache_clear()
    secret_email = "private-customer-999@example.com"
    with caplog.at_level(logging.INFO):
        res = send_email_if_configured(secret_email, "Order #KO-SECRET-123", "Hello")
    assert res["delivered"] is False
    assert secret_email not in caplog.text
    assert "Order #KO-SECRET-123" not in caplog.text


def test_image_max_pixels_guard_configured():
    assert Image.MAX_IMAGE_PIXELS == 40_000_000
    assert storage.Image.MAX_IMAGE_PIXELS == 40_000_000
    assert media_service.Image.MAX_IMAGE_PIXELS == 40_000_000

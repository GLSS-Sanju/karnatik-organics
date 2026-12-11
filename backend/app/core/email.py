"""Optional SMTP email helper (degrades cleanly when SMTP is unconfigured)."""

import logging
import smtplib
from email.message import EmailMessage
from typing import Dict

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_email_if_configured(to_email: str, subject: str, body_text: str) -> Dict[str, object]:
    """Send plain-text notification email if SMTP settings are configured."""
    settings = get_settings()
    if not settings.smtp_configured:
        logger.info("SMTP not configured; skipped outbound email to %s (%s).", to_email, subject)
        return {"delivered": False, "reason": "smtp_not_configured"}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg.set_content(body_text)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_user and settings.smtp_password:
                client.login(settings.smtp_user, settings.smtp_password)
            client.send_message(msg)
        return {"delivered": True, "reason": "sent"}
    except Exception as exc:  # noqa: BLE001
        logger.warning("SMTP delivery failed for %s: %s", to_email, type(exc).__name__)
        return {"delivered": False, "reason": "smtp_error"}

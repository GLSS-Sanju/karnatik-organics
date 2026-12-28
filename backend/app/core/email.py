"""Optional SMTP email helper (degrades cleanly when SMTP is unconfigured)."""

import logging
import smtplib
from email.message import EmailMessage
from typing import Dict, List, Optional, Tuple

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_email_if_configured(
    to_email: str,
    subject: str,
    body_text: str,
    attachments: Optional[List[Tuple[str, bytes, str]]] = None,
    timeout_seconds: int = 10,
) -> Dict[str, object]:
    """Send plain-text email (with optional file attachments) if SMTP is configured."""
    settings = get_settings()
    if not settings.smtp_configured:
        logger.info("SMTP not configured; skipped outbound email.")
        return {"delivered": False, "reason": "smtp_not_configured"}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg.set_content(body_text)

    for item in attachments or []:
        filename, content, mime_type = item
        maintype, _, subtype = (mime_type or "application/octet-stream").partition("/")
        msg.add_attachment(
            content,
            maintype=maintype or "application",
            subtype=subtype or "octet-stream",
            filename=filename,
        )

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=timeout_seconds) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_user and settings.smtp_password:
                client.login(settings.smtp_user, settings.smtp_password)
            client.send_message(msg)
        return {"delivered": True, "reason": "sent"}
    except Exception as exc:  # noqa: BLE001
        logger.warning("SMTP delivery failed (%s).", type(exc).__name__)
        return {"delivered": False, "reason": "smtp_error"}

"""Razorpay payment service with server-side HMAC-SHA256 verification and safe mock mode.

When RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET are blank, all operations execute in
deterministic mock mode (never making real network calls or real charges).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request
import uuid
from decimal import Decimal
from typing import Any, Dict

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MOCK_KEY_ID = "rzp_test_mock_local"
_MOCK_SECRET = "mock_razorpay_secret_not_for_production"


def _effective_secrets() -> tuple[str, str, str, bool]:
    settings = get_settings()
    if settings.razorpay_configured:
        return (
            settings.razorpay_key_id.strip(),
            settings.razorpay_key_secret.strip(),
            (settings.razorpay_webhook_secret or settings.razorpay_key_secret).strip(),
            False,
        )
    if not settings.mock_payments_allowed:
        raise RuntimeError(
            "Razorpay keys (RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET) are not configured. "
            "Mock payments are disabled by default (set ALLOW_MOCK_PAYMENTS=true only in local testing)."
        )
    # Explicit opt-in mock mode for local/automated testing only (never allowed in production)
    return (
        _MOCK_KEY_ID,
        _MOCK_SECRET,
        (settings.razorpay_webhook_secret or _MOCK_SECRET).strip(),
        True,
    )


def amount_inr_to_paise(amount_inr: Decimal) -> int:
    return int((Decimal(amount_inr) * Decimal("100")).quantize(Decimal("1")))


def create_razorpay_order(
    *,
    order_number: str,
    amount_inr: Decimal,
    notes: Dict[str, str] | None = None,
) -> Dict[str, Any]:
    """Create a Razorpay order (or safe mock order when keys are empty)."""
    key_id, key_secret, _wh_secret, is_mock = _effective_secrets()
    amount_paise = amount_inr_to_paise(amount_inr)
    if amount_paise <= 0:
        raise ValueError("Order amount must be greater than zero.")

    if is_mock:
        mock_order_id = f"order_mock_{uuid.uuid4().hex[:14]}"
        logger.info("Razorpay mock mode: created %s for %s", mock_order_id, order_number)
        return {
            "razorpay_order_id": mock_order_id,
            "amount_paise": amount_paise,
            "currency": "INR",
            "key_id": key_id,
            "mock_mode": True,
            "status": "created",
        }

    body = json.dumps(
        {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": order_number[:40],
            "notes": notes or {"order_number": order_number},
        }
    ).encode("utf-8")
    auth = base64.b64encode(f"{key_id}:{key_secret}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        "https://api.razorpay.com/v1/orders",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        logger.warning("Razorpay order creation failed with HTTP %s", exc.code)
        raise RuntimeError("Unable to initialize Razorpay payment order.") from exc
    except Exception as exc:
        logger.warning("Razorpay order creation error: %s", type(exc).__name__)
        raise RuntimeError("Payment gateway temporarily unreachable.") from exc

    return {
        "razorpay_order_id": data["id"],
        "amount_paise": int(data["amount"]),
        "currency": data.get("currency", "INR"),
        "key_id": key_id,
        "mock_mode": False,
        "status": data.get("status", "created"),
    }


def compute_payment_signature(razorpay_order_id: str, razorpay_payment_id: str) -> str:
    """Compute expected HMAC-SHA256 payment signature."""
    _key_id, key_secret, _wh_secret, _is_mock = _effective_secrets()
    payload = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    return hmac.new(key_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_payment_signature(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> bool:
    """Constant-time verification of Razorpay Checkout payment signature (fails closed)."""
    if not razorpay_order_id or not razorpay_payment_id or not razorpay_signature:
        return False
    try:
        expected = compute_payment_signature(razorpay_order_id, razorpay_payment_id)
    except RuntimeError:
        return False
    return hmac.compare_digest(expected, razorpay_signature.strip())


def compute_webhook_signature(raw_body: bytes) -> str:
    _key_id, _key_secret, wh_secret, _is_mock = _effective_secrets()
    return hmac.new(wh_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def verify_webhook_signature(raw_body: bytes, signature_header: str) -> bool:
    """Constant-time verification of Razorpay webhook X-Razorpay-Signature header (fails closed)."""
    if not signature_header:
        return False
    try:
        expected = compute_webhook_signature(raw_body)
    except RuntimeError:
        return False
    return hmac.compare_digest(expected, signature_header.strip())


def refund_razorpay_payment(
    *,
    razorpay_payment_id: str,
    amount_inr: Decimal,
    reason: str = "Order cancelled / refunded",
) -> Dict[str, Any]:
    """Refund a captured Razorpay payment (or deterministic mock refund when keys are empty)."""
    key_id, key_secret, _wh_secret, is_mock = _effective_secrets()
    amount_paise = amount_inr_to_paise(amount_inr)

    if is_mock or razorpay_payment_id.startswith("pay_mock_"):
        mock_refund_id = f"rfnd_mock_{uuid.uuid4().hex[:14]}"
        logger.info("Razorpay mock mode: refunded %s -> %s", razorpay_payment_id, mock_refund_id)
        return {
            "refund_id": mock_refund_id,
            "payment_id": razorpay_payment_id,
            "amount_paise": amount_paise,
            "status": "processed",
            "mock_mode": True,
        }

    body = json.dumps({"amount": amount_paise, "notes": {"reason": reason[:200]}}).encode("utf-8")
    auth = base64.b64encode(f"{key_id}:{key_secret}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        f"https://api.razorpay.com/v1/payments/{razorpay_payment_id}/refund",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        logger.warning("Razorpay refund failed: %s", type(exc).__name__)
        raise RuntimeError("Unable to process Razorpay refund.") from exc

    return {
        "refund_id": data["id"],
        "payment_id": razorpay_payment_id,
        "amount_paise": int(data.get("amount", amount_paise)),
        "status": data.get("status", "processed"),
        "mock_mode": False,
    }

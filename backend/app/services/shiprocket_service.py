"""Shiprocket shipping service with safe mock mode when credentials are empty.

When SHIPROCKET_API_EMAIL / SHIPROCKET_API_PASSWORD are blank, every operation
runs in deterministic mock mode and never creates real courier shipments.
"""

from __future__ import annotations

import hmac
import json
import logging
import urllib.request
import uuid
from typing import Any, Dict, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_SR_BASE = "https://apiv2.shiprocket.in/v1/external"
_MOCK_WEBHOOK_TOKEN = "mock_shiprocket_token_not_for_production"


def _is_mock() -> bool:
    return not get_settings().shiprocket_configured


def verify_shiprocket_webhook_token(provided_token: str) -> bool:
    """Constant-time verification of Shiprocket webhook x-api-key header."""
    settings = get_settings()
    expected = (settings.shiprocket_webhook_token or "").strip()
    if not expected:
        if settings.is_production:
            return False
        expected = _MOCK_WEBHOOK_TOKEN
    if not provided_token:
        return False
    return hmac.compare_digest(expected, provided_token.strip())


def _authenticate() -> str:
    settings = get_settings()
    body = json.dumps(
        {
            "email": settings.shiprocket_api_email.strip(),
            "password": settings.shiprocket_api_password.strip(),
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{_SR_BASE}/auth/login",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    token = data.get("token")
    if not token:
        raise RuntimeError("Shiprocket authentication returned no token.")
    return str(token)


def _sr_request(method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    token = _authenticate()
    data_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{_SR_BASE}{path}",
        data=data_bytes,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        logger.warning("Shiprocket API error on %s %s: %s", method, path, type(exc).__name__)
        raise RuntimeError("Shiprocket service unavailable or rejected request.") from exc


def create_shiprocket_order(
    *,
    order_number: str,
    created_date: str,
    billing_name: str,
    billing_address: str,
    billing_city: str,
    billing_pincode: str,
    billing_state: str,
    billing_email: str,
    billing_phone: str,
    payment_method: str,
    subtotal_inr: float,
    items: list[dict[str, Any]],
    total_weight_kg: float = 0.5,
) -> Dict[str, Any]:
    """Create a Shiprocket order + shipment (or deterministic mock when keys are empty)."""
    if _is_mock():
        suffix = uuid.uuid4().hex[:8].upper()
        logger.info("Shiprocket mock mode: created shipment for %s", order_number)
        return {
            "shiprocket_order_id": f"SR-ORD-{suffix}",
            "shiprocket_shipment_id": f"SR-SHP-{suffix}",
            "status": "NEW",
            "mock_mode": True,
        }

    payload = {
        "order_id": order_number,
        "order_date": created_date,
        "pickup_location": "Primary",
        "billing_customer_name": billing_name,
        "billing_last_name": "",
        "billing_address": billing_address,
        "billing_city": billing_city,
        "billing_pincode": billing_pincode,
        "billing_state": billing_state,
        "billing_country": "India",
        "billing_email": billing_email,
        "billing_phone": billing_phone,
        "shipping_is_billing": True,
        "order_items": items,
        "payment_method": "COD" if payment_method == "cod" else "Prepaid",
        "sub_total": subtotal_inr,
        "length": 15,
        "breadth": 12,
        "height": 8,
        "weight": max(0.1, round(total_weight_kg, 2)),
    }
    data = _sr_request("POST", "/orders/create/adhoc", payload)
    return {
        "shiprocket_order_id": str(data.get("order_id", "")),
        "shiprocket_shipment_id": str(data.get("shipment_id", "")),
        "status": str(data.get("status", "NEW")),
        "mock_mode": False,
    }


def assign_shiprocket_awb(shipment_id: str) -> Dict[str, Any]:
    """Assign courier AWB code to a Shiprocket shipment (or mock AWB when keys are empty)."""
    if _is_mock() or shipment_id.startswith("SR-SHP-"):
        awb = f"MOCKAWB{uuid.uuid4().hex[:8].upper()}"
        logger.info("Shiprocket mock mode: assigned AWB %s to %s", awb, shipment_id)
        return {
            "awb_code": awb,
            "courier_name": "Karnatik Mock Express",
            "tracking_url": f"https://shiprocket.co/tracking/{awb}",
            "status": "AWB Assigned",
            "mock_mode": True,
        }

    data = _sr_request("POST", "/courier/assign/awb", {"shipment_id": shipment_id})
    awb_data = ((data.get("response") or {}).get("data")) or {}
    awb_code = str(awb_data.get("awb_code") or "")
    return {
        "awb_code": awb_code,
        "courier_name": str(awb_data.get("courier_name") or "Courier"),
        "tracking_url": f"https://shiprocket.co/tracking/{awb_code}" if awb_code else "",
        "status": "AWB Assigned",
        "mock_mode": False,
    }


def track_shiprocket_awb(awb_code: str) -> Dict[str, Any]:
    """Fetch live tracking status by AWB code (or mock tracking when keys are empty)."""
    if _is_mock() or awb_code.startswith("MOCKAWB"):
        return {
            "awb_code": awb_code,
            "current_status": "In Transit (Mock)",
            "tracking_url": f"https://shiprocket.co/tracking/{awb_code}",
            "activities": [
                {"status": "AWB Assigned", "location": "Shivamogga Hub"},
                {"status": "In Transit (Mock)", "location": "Bengaluru Sorting Centre"},
            ],
            "mock_mode": True,
        }

    data = _sr_request("GET", f"/courier/track/awb/{awb_code}")
    tdata = data.get("tracking_data") or {}
    tracks = tdata.get("shipment_track") or []
    current_status = tracks[0].get("current_status") if tracks else "In Transit"
    return {
        "awb_code": awb_code,
        "current_status": str(current_status),
        "tracking_url": str(tdata.get("track_url") or f"https://shiprocket.co/tracking/{awb_code}"),
        "activities": tdata.get("shipment_track_activities") or [],
        "mock_mode": False,
    }


def cancel_shiprocket_order(shiprocket_order_id: str) -> Dict[str, Any]:
    """Cancel a Shiprocket order/shipment (or mock cancellation when keys are empty)."""
    if _is_mock() or shiprocket_order_id.startswith("SR-ORD-"):
        logger.info("Shiprocket mock mode: cancelled %s", shiprocket_order_id)
        return {
            "shiprocket_order_id": shiprocket_order_id,
            "status": "Cancelled",
            "mock_mode": True,
        }

    _sr_request("POST", "/orders/cancel", {"ids": [shiprocket_order_id]})
    return {
        "shiprocket_order_id": shiprocket_order_id,
        "status": "Cancelled",
        "mock_mode": False,
    }

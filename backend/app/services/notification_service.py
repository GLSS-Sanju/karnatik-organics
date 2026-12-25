"""Order alerts, CRM 10-25 day two-stage reminders, and optional SMTP / ntfy dispatch."""

import logging
import secrets
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.email import send_email_if_configured
from app.core.security import hash_lookup_key
from app.models.operations import AdminNotification, CrmFollowup, CustomerNotification, StoreSettings
from app.models.order import Order, OrderItem

logger = logging.getLogger(__name__)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def dispatch_ntfy_if_configured(ntfy_url: str, title: str, message: str) -> bool:
    """Send zero-cost mobile/desktop push notification via ntfy webhook if configured."""
    settings = get_settings()
    cleaned = (ntfy_url or "").strip()
    if not cleaned or settings.app_env == "testing":
        return False
    if not cleaned.startswith(("https://", "http://")):
        return False
    try:
        req = urllib.request.Request(
            cleaned,
            data=message.encode("utf-8"),
            method="POST",
            headers={
                "Title": title[:120],
                "Priority": "high",
                "Tags": "soap,shopping_bag",
            },
        )
        with urllib.request.urlopen(req, timeout=2):
            return True
    except Exception as exc:  # noqa: BLE001
        logger.info("ntfy push skipped (%s).", type(exc).__name__)
        return False


def dispatch_admin_external_alert(
    store_settings: StoreSettings, *, title: str, message: str
) -> None:
    """Best-effort dispatch to optional SMTP owner email and optional ntfy mobile topic."""
    dispatch_ntfy_if_configured(store_settings.ntfy_topic_url, title, message)
    if store_settings.business_email:
        send_email_if_configured(
            to_email=store_settings.business_email,
            subject=f"[Karnatik Admin Alert] {title}",
            body_text=message,
        )


def create_order_placed_notification(
    db: Session,
    order: Order,
    items: Iterable[OrderItem],
    store_settings: StoreSettings,
) -> None:
    """Create immediate Admin + Customer notifications and schedule 2-time CRM reminders (10-25d)."""
    items_list = list(items)
    total_soaps = sum(i.quantity for i in items_list)
    items_summary = ", ".join(f"{i.product_name_snapshot} x{i.quantity}" for i in items_list)[:480]

    title = f"New Order {order.order_number} ({total_soaps} soap{'s' if total_soaps != 1 else ''})"
    admin_msg = (
        f"{order.customer_name_snapshot} ({order.customer_mobile_snapshot}) placed order "
        f"{order.order_number} for {total_soaps} soap(s): {items_summary}. "
        f"Total: INR {order.total_inr:.2f}."
    )

    db.add(
        AdminNotification(
            order_id=order.id,
            notification_type="new_order",
            title=title,
            message=admin_msg,
            customer_name=order.customer_name_snapshot,
            customer_mobile=order.customer_mobile_snapshot,
            soap_count=total_soaps,
            items_summary=items_summary,
            is_read=False,
        )
    )

    db.add(
        CustomerNotification(
            user_id=order.user_id,
            order_id=order.id,
            title=f"Order Placed: {order.order_number}",
            message=(
                f"Thank you for ordering {total_soaps} handmade soap(s) ({items_summary}). "
                f"We will send confirmation and your estimated delivery date shortly."
            ),
            is_read=False,
        )
    )

    now = utcnow()
    min_days = max(1, int(store_settings.crm_reminder_min_days or 10))
    max_days = max(min_days + 1, int(store_settings.crm_reminder_max_days or 25))
    rem2_days = max(min_days + 1, max_days - 3)
    if rem2_days > max_days:
        rem2_days = max_days

    db.add(
        CrmFollowup(
            order_id=order.id,
            user_id=order.user_id,
            customer_name=order.customer_name_snapshot,
            customer_mobile=order.customer_mobile_snapshot,
            soaps_summary=items_summary or "Handmade Soap Order",
            total_soaps=total_soaps,
            reminder_1_due_at=now + timedelta(days=min_days),
            reminder_2_due_at=now + timedelta(days=rem2_days),
            status="pending",
            created_at=now,
            updated_at=now,
        )
    )

    dispatch_admin_external_alert(store_settings, title=title, message=admin_msg)


def notify_customer_order_update(
    db: Session,
    order: Order,
    *,
    stage_label: str,
    note: Optional[str],
    location: Optional[str],
    expected_delivery_date: Optional[datetime],
) -> None:
    """Create in-app notification & optional email whenever Admin confirms or updates tracking."""
    parts = [f"Order {order.order_number} status is now '{stage_label}'."]
    if expected_delivery_date:
        parts.append(f"Expected delivery: {ensure_utc(expected_delivery_date).strftime('%d %b %Y')}.")
    if location:
        parts.append(f"Location: {location}.")
    if note:
        parts.append(note)
    msg = " ".join(parts)
    title = f"Order {order.order_number}: {stage_label}"

    db.add(
        CustomerNotification(
            user_id=order.user_id,
            order_id=order.id,
            title=title,
            message=msg,
            is_read=False,
        )
    )
    if order.customer_email_snapshot:
        send_email_if_configured(
            to_email=order.customer_email_snapshot,
            subject=f"[Karnatik Organics] {title}",
            body_text=msg,
        )


def is_promo_offer_live(store_settings: StoreSettings) -> bool:
    """Return True when promo banner is enabled and within any configured start/end time window."""
    if not store_settings.promo_banner_enabled:
        return False
    now = utcnow()
    if store_settings.promo_starts_at and now < ensure_utc(store_settings.promo_starts_at):
        return False
    if store_settings.promo_ends_at and now > ensure_utc(store_settings.promo_ends_at):
        return False
    return True


def assign_order_delivery_otp(db: Session, order: Order, *, notify_customer: bool = True) -> str:
    """Generate a 6-digit Flipkart/Amazon-style delivery OTP visible only to the owning customer."""
    otp_plain = str(secrets.randbelow(900000) + 100000)
    now = utcnow()
    order.delivery_otp_encrypted = otp_plain
    order.delivery_otp_hash = hash_lookup_key(otp_plain, purpose="delivery_otp")
    order.delivery_otp_generated_at = now
    order.delivery_otp_verified_at = None
    order.delivery_otp_attempts = 0
    order.delivery_override_reason = None
    if notify_customer:
        db.add(
            CustomerNotification(
                user_id=order.user_id,
                order_id=order.id,
                title=f"Delivery OTP Ready: {order.order_number}",
                message=(
                    f"Your 6-digit Delivery OTP for Order {order.order_number} is now visible inside "
                    f"My Account -> Orders and Track Delivery. Share it ONLY with the delivery person at delivery."
                ),
                is_read=False,
            )
        )
    return otp_plain


def evaluate_due_crm_followups(db: Session, store_settings: StoreSettings) -> int:
    """Emit Reminder #1 (Day 10+) and Reminder #2 (up to Day 25) admin notifications once due."""
    now = utcnow()
    rows = db.execute(
        select(CrmFollowup).where(CrmFollowup.status.in_(("pending", "contacted")))
    ).scalars().all()

    created_count = 0
    for row in rows:
        due1 = ensure_utc(row.reminder_1_due_at)
        due2 = ensure_utc(row.reminder_2_due_at)

        if row.reminder_1_notified_at is None and now >= due1:
            title = f"CRM Follow-Up #1: {row.customer_name}"
            msg = (
                f"10-25 day reminder #1 for {row.customer_name} (Mobile: {row.customer_mobile}). "
                f"Previously ordered {row.total_soaps} soap(s): {row.soaps_summary}."
            )
            db.add(
                AdminNotification(
                    order_id=row.order_id,
                    notification_type="crm_reminder_1",
                    title=title,
                    message=msg,
                    customer_name=row.customer_name,
                    customer_mobile=row.customer_mobile,
                    soap_count=row.total_soaps,
                    items_summary=row.soaps_summary,
                    is_read=False,
                )
            )
            row.reminder_1_notified_at = now
            row.updated_at = now
            created_count += 1
            dispatch_admin_external_alert(store_settings, title=title, message=msg)

        if row.reminder_2_notified_at is None and now >= due2:
            title = f"CRM Follow-Up #2: {row.customer_name}"
            msg = (
                f"Final 10-25 day reminder #2 for {row.customer_name} (Mobile: {row.customer_mobile}). "
                f"Previously ordered {row.total_soaps} soap(s): {row.soaps_summary}."
            )
            db.add(
                AdminNotification(
                    order_id=row.order_id,
                    notification_type="crm_reminder_2",
                    title=title,
                    message=msg,
                    customer_name=row.customer_name,
                    customer_mobile=row.customer_mobile,
                    soap_count=row.total_soaps,
                    items_summary=row.soaps_summary,
                    is_read=False,
                )
            )
            row.reminder_2_notified_at = now
            row.updated_at = now
            created_count += 1
            dispatch_admin_external_alert(store_settings, title=title, message=msg)

    if created_count:
        db.flush()
    return created_count

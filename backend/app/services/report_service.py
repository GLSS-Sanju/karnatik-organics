"""Sales analytics, dashboard aggregation, and CSV/Excel report exports."""

import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.security import sanitize_csv_cell
from app.models.operations import AdminNotification, CrmFollowup, InvestmentRecord, StoreSettings
from app.models.order import Order, OrderItem
from app.models.product import Inventory, Product
from app.models.user import CustomerProfile, User
from app.schemas.admin import (
    DashboardOut,
    LowStockAlertOut,
    ProductSalesOut,
    PublicStoreInfoOut,
    SalesPointOut,
    SalesReportOut,
)
from app.schemas.order import OrderSummaryOut
from app.services.notification_service import ensure_utc, evaluate_due_crm_followups, is_promo_offer_live
from app.services.order_service import get_store_settings


def _period_bucket(dt: datetime, period_type: str) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if period_type == "monthly":
        return dt.strftime("%Y-%m")
    if period_type == "weekly":
        iso = dt.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return dt.strftime("%Y-%m-%d")


def serialize_store_info(
    row: StoreSettings,
    *,
    payment_gateway_enabled: bool,
    include_admin_secrets: bool = False,
) -> PublicStoreInfoOut:
    """Build PublicStoreInfoOut cleanly for storefront and admin settings endpoints."""
    return PublicStoreInfoOut(
        business_name=row.business_name,
        tagline=getattr(row, "tagline", "Feel the real. Be the real.") or "Feel the real. Be the real.",
        logo_url=getattr(row, "logo_url", None),
        previous_logo_url=getattr(row, "previous_logo_url", None) if include_admin_secrets else None,
        favicon_url=getattr(row, "favicon_url", None),
        og_image_url=getattr(row, "og_image_url", None),
        brand_primary_hex=getattr(row, "brand_primary_hex", "#9C2220") or "#9C2220",
        brand_hover_hex=getattr(row, "brand_hover_hex", "#7E1B19") or "#7E1B19",
        branding_version=int(getattr(row, "branding_version", 1) or 1),
        gst_enabled=bool(getattr(row, "gst_enabled", False)),
        gstin=str(getattr(row, "gstin", "") or ""),
        business_state=str(getattr(row, "business_state", "Karnataka") or "Karnataka"),
        default_gst_percent=Decimal(getattr(row, "default_gst_percent", Decimal("18.00")) or Decimal("18.00")),
        gst_price_mode=str(getattr(row, "gst_price_mode", "inclusive") or "inclusive"),
        invoice_prefix=str(getattr(row, "invoice_prefix", "KO-INV") or "KO-INV"),
        our_story_heading=getattr(row, "our_story_heading", None),
        our_story_body=getattr(row, "our_story_body", None),
        our_story_mission=getattr(row, "our_story_mission", None),
        our_story_vision=getattr(row, "our_story_vision", None),
        business_email=row.business_email,
        business_phone=row.business_phone,
        whatsapp_number=row.whatsapp_number,
        business_address=row.business_address,
        shipping_fee_inr=Decimal(row.shipping_fee_inr),
        free_shipping_threshold_inr=Decimal(row.free_shipping_threshold_inr),
        cod_enabled=row.cod_enabled,
        upi_manual_enabled=row.upi_manual_enabled,
        upi_vpa=row.upi_vpa if (include_admin_secrets or row.upi_manual_enabled) else "",
        upi_payee_name=row.upi_payee_name if (include_admin_secrets or row.upi_manual_enabled) else "",
        newsletter_enabled=row.newsletter_enabled,
        google_maps_embed_url=row.google_maps_embed_url,
        payment_gateway_enabled=payment_gateway_enabled,
        reservation_hold_minutes=row.reservation_hold_minutes,
        crm_reminder_min_days=row.crm_reminder_min_days,
        crm_reminder_max_days=row.crm_reminder_max_days,
        ntfy_topic_url=row.ntfy_topic_url if include_admin_secrets else "",
        promo_banner_enabled=row.promo_banner_enabled,
        promo_banner_text=row.promo_banner_text,
        promo_offer_percent=Decimal(row.promo_offer_percent or 0),
        promo_offer_code=(row.promo_offer_code or "") if include_admin_secrets else "",
        promo_starts_at=row.promo_starts_at,
        promo_ends_at=row.promo_ends_at,
        promo_offer_live=is_promo_offer_live(row),
        support_hours=row.support_hours,
        support_notes=row.support_notes,
    )


def compute_cancel_state(order: Order) -> Tuple[bool, Optional[str], datetime]:
    """Compute whether a customer may cancel within 24 hours and before shipping."""
    window_end = ensure_utc(order.created_at) + timedelta(hours=24)
    if order.status not in ("order_placed", "order_confirmed"):
        return False, f"Locked: order is already {order.status.replace('_', ' ')}", window_end
    if utcnow() > window_end:
        return False, "Locked: 24-hour cancellation window expired", window_end
    return True, None, window_end


def order_to_summary(
    order: Order, item_count: int, *, include_customer_otp: bool = False
) -> OrderSummaryOut:
    can_cancel, cancel_reason, window_end = compute_cancel_state(order)
    customer_otp = None
    if (
        include_customer_otp
        and order.delivery_otp_encrypted
        and order.status not in ("delivered", "cancelled")
    ):
        customer_otp = order.delivery_otp_encrypted
    return OrderSummaryOut(
        id=order.id,
        order_number=order.order_number,
        customer_name_snapshot=order.customer_name_snapshot,
        customer_email_snapshot=order.customer_email_snapshot,
        customer_mobile_snapshot=order.customer_mobile_snapshot,
        subtotal_inr=Decimal(order.subtotal_inr),
        discount_inr=Decimal(order.discount_inr or 0),
        coupon_code=order.coupon_code,
        coupon_discount_percent=(
            Decimal(order.coupon_discount_percent) if order.coupon_discount_percent is not None else None
        ),
        shipping_charge_inr=Decimal(order.shipping_charge_inr),
        total_inr=Decimal(order.total_inr),
        invoice_number=getattr(order, "invoice_number", None),
        gst_enabled_snapshot=bool(getattr(order, "gst_enabled_snapshot", False)),
        gstin_snapshot=str(getattr(order, "gstin_snapshot", "") or ""),
        gst_price_mode_snapshot=str(getattr(order, "gst_price_mode_snapshot", "inclusive") or "inclusive"),
        gst_place_of_supply=str(getattr(order, "gst_place_of_supply", "") or ""),
        taxable_value_inr=Decimal(getattr(order, "taxable_value_inr", 0) or 0),
        cgst_inr=Decimal(getattr(order, "cgst_inr", 0) or 0),
        sgst_inr=Decimal(getattr(order, "sgst_inr", 0) or 0),
        igst_inr=Decimal(getattr(order, "igst_inr", 0) or 0),
        total_gst_inr=Decimal(getattr(order, "total_gst_inr", 0) or 0),
        razorpay_order_id=getattr(order, "razorpay_order_id", None),
        razorpay_payment_id=getattr(order, "razorpay_payment_id", None),
        razorpay_refund_id=getattr(order, "razorpay_refund_id", None),
        shiprocket_order_id=getattr(order, "shiprocket_order_id", None),
        shiprocket_shipment_id=getattr(order, "shiprocket_shipment_id", None),
        shiprocket_awb_code=getattr(order, "shiprocket_awb_code", None),
        shiprocket_courier_name=getattr(order, "shiprocket_courier_name", None),
        shiprocket_tracking_status=getattr(order, "shiprocket_tracking_status", None),
        shiprocket_tracking_url=getattr(order, "shiprocket_tracking_url", None),
        status=order.status,
        tracking_stage=order.tracking_stage or order.status,
        tracking_location=order.tracking_location,
        expected_delivery_date=order.expected_delivery_date,
        confirmed_at=order.confirmed_at,
        delivered_at=order.delivered_at,
        gps_verified=bool(order.gps_verified),
        assigned_delivery_user_id=order.assigned_delivery_user_id,
        delivery_otp_ready=bool(order.delivery_otp_hash),
        delivery_otp_verified_at=order.delivery_otp_verified_at,
        delivery_override_reason=order.delivery_override_reason,
        customer_delivery_otp=customer_otp,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        item_count=item_count,
        can_cancel=can_cancel,
        cancel_locked_reason=cancel_reason,
        cancel_window_expires_at=window_end,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def build_dashboard_stats(db: Session) -> DashboardOut:
    """Compute admin dashboard KPIs, P&L profit/loss, low-stock alerts, recent orders, and chart data."""
    store_settings = get_store_settings(db)
    if evaluate_due_crm_followups(db, store_settings):
        db.commit()

    total_customers = (
        db.execute(select(func.count(User.id)).where(User.user_type == "customer")).scalar() or 0
    )
    total_products = db.execute(select(func.count(Product.id))).scalar() or 0

    # Aggregate order counts in SQL instead of loading all historical orders into Python
    status_counts: Dict[str, int] = {
        st: int(cnt)
        for st, cnt in db.execute(select(Order.status, func.count(Order.id)).group_by(Order.status))
    }
    total_orders = sum(status_counts.values())
    confirmed_orders = int(
        db.execute(
            select(func.count(Order.id)).where(
                (Order.confirmed_at.is_not(None))
                | Order.status.in_(
                    ("order_confirmed", "processing", "shipped", "out_for_delivery", "delivered")
                )
            )
        ).scalar()
        or 0
    )
    pending_orders = sum(
        status_counts.get(s, 0)
        for s in ("order_placed", "order_confirmed", "processing", "shipped", "out_for_delivery")
    )
    completed_orders = status_counts.get("delivered", 0)
    cancelled_orders = status_counts.get("cancelled", 0)

    rev_row = db.execute(
        select(
            func.coalesce(func.sum(Order.total_inr), 0),
            func.coalesce(func.sum(Order.subtotal_inr), 0),
            func.coalesce(func.sum(Order.discount_inr), 0),
            func.coalesce(func.sum(Order.shipping_charge_inr), 0),
        ).where(Order.status != "cancelled")
    ).one()
    total_revenue = Decimal(rev_row[0] or 0)
    gross_sales = Decimal(rev_row[1] or 0)
    total_discounts = Decimal(rev_row[2] or 0)
    shipping_collected = Decimal(rev_row[3] or 0)

    total_cost = Decimal(
        db.execute(
            select(func.coalesce(func.sum(OrderItem.unit_cost_inr * OrderItem.quantity), 0))
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.status != "cancelled")
        ).scalar()
        or 0
    )

    net_merchandise = total_revenue - shipping_collected
    profit_or_loss = (net_merchandise - total_cost).quantize(Decimal("0.01"))
    net_profit = profit_or_loss if profit_or_loss > Decimal("0.00") else Decimal("0.00")
    net_loss = (-profit_or_loss) if profit_or_loss < Decimal("0.00") else Decimal("0.00")

    total_invested = Decimal(
        db.execute(select(func.coalesce(func.sum(InvestmentRecord.amount_inr), 0))).scalar() or 0
    ).quantize(Decimal("0.01"))
    inventory_cost_value = Decimal(
        db.execute(
            select(func.coalesce(func.sum(Product.cost_price_inr * Inventory.available_quantity), 0))
            .join(Inventory, Inventory.product_id == Product.id)
            .where(Inventory.available_quantity > 0)
        ).scalar()
        or 0
    ).quantize(Decimal("0.01"))
    investment_net_balance = (net_merchandise - total_invested).quantize(Decimal("0.01"))

    unread_notifications_count = (
        db.execute(select(func.count(AdminNotification.id)).where(AdminNotification.is_read.is_(False))).scalar()
        or 0
    )
    now = utcnow()
    due_crm_count = int(
        db.execute(
            select(func.count(CrmFollowup.id)).where(
                CrmFollowup.status.in_(("pending", "contacted")),
                (
                    (CrmFollowup.reminder_1_notified_at.is_(None) & (CrmFollowup.reminder_1_due_at <= now))
                    | (CrmFollowup.reminder_2_notified_at.is_(None) & (CrmFollowup.reminder_2_due_at <= now))
                    | ((CrmFollowup.status == "pending") & (CrmFollowup.reminder_1_due_at <= now))
                ),
            )
        ).scalar()
        or 0
    )

    # Low stock products (bounded to top 50 alerts)
    inv_rows = db.execute(
        select(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .where(Inventory.available_quantity <= Inventory.low_stock_threshold)
        .order_by(Inventory.available_quantity.asc())
        .limit(50)
    ).all()
    low_stock_count = int(
        db.execute(
            select(func.count(Inventory.id)).where(
                Inventory.available_quantity <= Inventory.low_stock_threshold
            )
        ).scalar()
        or 0
    )
    low_stock_products = [
        LowStockAlertOut(
            product_id=p.id,
            sku=p.sku,
            name=p.name,
            available_quantity=inv.available_quantity,
            low_stock_threshold=inv.low_stock_threshold,
            stock_status=inv.stock_status,
        )
        for p, inv in inv_rows
    ]

    # Recent 8 orders fetched via LIMIT 8 (indexed created_at)
    recent_slice = db.execute(
        select(Order).order_by(Order.created_at.desc()).limit(8)
    ).scalars().all()
    recent_ids = [o.id for o in recent_slice]
    item_counts: Dict[object, int] = {}
    if recent_ids:
        for oid, qty_sum in db.execute(
            select(OrderItem.order_id, func.coalesce(func.sum(OrderItem.quantity), 0))
            .where(OrderItem.order_id.in_(recent_ids))
            .group_by(OrderItem.order_id)
        ):
            item_counts[oid] = int(qty_sum)

    recent_orders = [order_to_summary(o, item_counts.get(o.id, 0)) for o in recent_slice]

    # Daily sales series for the last 14 days (bounded query)
    cutoff = datetime.now(timezone.utc) - timedelta(days=13)
    cutoff_start = cutoff.replace(hour=0, minute=0, second=0, microsecond=0)
    buckets: Dict[str, Tuple[int, Decimal]] = {}
    for offset in range(14):
        day = (cutoff + timedelta(days=offset)).strftime("%Y-%m-%d")
        buckets[day] = (0, Decimal("0.00"))

    recent_sales_rows = db.execute(
        select(Order.created_at, Order.total_inr).where(
            Order.status != "cancelled",
            Order.created_at >= cutoff_start,
        )
    ).all()
    for created_at, total_inr in recent_sales_rows:
        key = _period_bucket(created_at, "daily")
        if key in buckets:
            cnt, rev = buckets[key]
            buckets[key] = (cnt + 1, rev + Decimal(total_inr))

    sales_overview = [
        SalesPointOut(period=k, orders_count=v[0], revenue_inr=v[1].quantize(Decimal("0.01")))
        for k, v in sorted(buckets.items())
    ]

    return DashboardOut(
        total_customers=int(total_customers),
        total_orders=total_orders,
        total_products=int(total_products),
        total_revenue_inr=total_revenue.quantize(Decimal("0.01")),
        confirmed_orders=confirmed_orders,
        gross_sales_inr=gross_sales.quantize(Decimal("0.01")),
        total_discounts_inr=total_discounts.quantize(Decimal("0.01")),
        total_cost_inr=total_cost.quantize(Decimal("0.01")),
        total_invested_inr=total_invested,
        inventory_cost_value_inr=inventory_cost_value,
        investment_net_balance_inr=investment_net_balance,
        shipping_collected_inr=shipping_collected.quantize(Decimal("0.01")),
        net_profit_inr=net_profit.quantize(Decimal("0.01")),
        net_loss_inr=net_loss.quantize(Decimal("0.01")),
        unread_notifications_count=int(unread_notifications_count),
        due_crm_count=int(due_crm_count),
        pending_orders=pending_orders,
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        low_stock_count=low_stock_count,
        low_stock_products=low_stock_products,
        recent_orders=recent_orders,
        sales_overview=sales_overview,
    )


def build_sales_report(
    db: Session,
    *,
    period_type: str = "daily",
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> SalesReportOut:
    """Aggregate sales metrics by period, product, and order status."""
    stmt = select(Order).order_by(Order.created_at.asc())
    if start_date:
        stmt = stmt.where(Order.created_at >= start_date)
    if end_date:
        stmt = stmt.where(Order.created_at <= end_date)
    orders = db.execute(stmt).scalars().all()

    status_breakdown: Dict[str, int] = defaultdict(int)
    series_map: Dict[str, Tuple[int, Decimal]] = defaultdict(lambda: (0, Decimal("0.00")))
    active_order_ids = []
    total_revenue = Decimal("0.00")

    for o in orders:
        status_breakdown[o.status] += 1
        if o.status != "cancelled":
            active_order_ids.append(o.id)
            total_revenue += Decimal(o.total_inr)
            bucket = _period_bucket(o.created_at, period_type)
            cnt, rev = series_map[bucket]
            series_map[bucket] = (cnt + 1, rev + Decimal(o.total_inr))

    time_series = [
        SalesPointOut(period=k, orders_count=v[0], revenue_inr=v[1].quantize(Decimal("0.01")))
        for k, v in sorted(series_map.items())
    ]

    product_agg: Dict[object, Tuple[str, int, Decimal]] = {}
    if active_order_ids:
        items = db.execute(
            select(OrderItem).where(OrderItem.order_id.in_(active_order_ids))
        ).scalars().all()
        for item in items:
            prev_name, prev_units, prev_rev = product_agg.get(
                item.product_id, (item.product_name_snapshot, 0, Decimal("0.00"))
            )
            product_agg[item.product_id] = (
                prev_name,
                prev_units + item.quantity,
                prev_rev + Decimal(item.line_total_inr),
            )

    product_sales = [
        ProductSalesOut(
            product_id=pid,
            product_name=name,
            units_sold=units,
            revenue_inr=rev.quantize(Decimal("0.01")),
        )
        for pid, (name, units, rev) in sorted(
            product_agg.items(), key=lambda kv: kv[1][2], reverse=True
        )
    ]
    best_selling = sorted(product_sales, key=lambda p: p.units_sold, reverse=True)[:5]

    return SalesReportOut(
        period_type=period_type,
        total_orders=len(orders),
        total_revenue_inr=total_revenue.quantize(Decimal("0.01")),
        status_breakdown=dict(status_breakdown),
        time_series=time_series,
        product_sales=product_sales,
        best_selling_products=best_selling,
    )


def export_sales_csv(report: SalesReportOut) -> bytes:
    """Render sanitized CSV bytes (protected against spreadsheet formula injection)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Karnatik Organics Sales Report"])
    writer.writerow(["Period Type", sanitize_csv_cell(report.period_type)])
    writer.writerow(["Total Orders", report.total_orders])
    writer.writerow(["Total Revenue (INR)", f"{report.total_revenue_inr:.2f}"])
    writer.writerow([])

    writer.writerow(["Period Breakdown"])
    writer.writerow(["Period", "Orders Count", "Revenue (INR)"])
    for pt in report.time_series:
        writer.writerow(
            [sanitize_csv_cell(pt.period), pt.orders_count, f"{pt.revenue_inr:.2f}"]
        )

    writer.writerow([])
    writer.writerow(["Product-wise Sales"])
    writer.writerow(["Product Name", "Units Sold", "Revenue (INR)"])
    for prod in report.product_sales:
        writer.writerow(
            [
                sanitize_csv_cell(prod.product_name),
                prod.units_sold,
                f"{prod.revenue_inr:.2f}",
            ]
        )

    writer.writerow([])
    writer.writerow(["Order Status Breakdown"])
    writer.writerow(["Status", "Count"])
    for st, cnt in sorted(report.status_breakdown.items()):
        writer.writerow([sanitize_csv_cell(st), cnt])

    return buf.getvalue().encode("utf-8-sig")


def export_sales_xlsx(report: SalesReportOut) -> bytes:
    """Render formatted Excel (.xlsx) workbook with sanitized string cells."""
    wb = Workbook()
    bold = Font(bold=True)

    ws_summary = wb.active
    ws_summary.title = "Summary & Periods"
    ws_summary.append(["Karnatik Organics Sales Report"])
    ws_summary["A1"].font = bold
    ws_summary.append(["Period Type", sanitize_csv_cell(report.period_type)])
    ws_summary.append(["Total Orders", report.total_orders])
    ws_summary.append(["Total Revenue (INR)", float(report.total_revenue_inr)])
    ws_summary.append([])
    ws_summary.append(["Period", "Orders Count", "Revenue (INR)"])
    for cell in ws_summary[6]:
        cell.font = bold
    for pt in report.time_series:
        ws_summary.append(
            [sanitize_csv_cell(pt.period), pt.orders_count, float(pt.revenue_inr)]
        )

    ws_products = wb.create_sheet(title="Product Sales")
    ws_products.append(["Product Name", "Units Sold", "Revenue (INR)"])
    for cell in ws_products[1]:
        cell.font = bold
    for prod in report.product_sales:
        ws_products.append(
            [sanitize_csv_cell(prod.product_name), prod.units_sold, float(prod.revenue_inr)]
        )

    ws_status = wb.create_sheet(title="Order Status")
    ws_status.append(["Status", "Order Count"])
    for cell in ws_status[1]:
        cell.font = bold
    for st, cnt in sorted(report.status_breakdown.items()):
        ws_status.append([sanitize_csv_cell(st), cnt])

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _write_csv_table(headers: List[str], rows: List[List[object]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([sanitize_csv_cell(str(col)) if isinstance(col, str) else col for col in row])
    return buf.getvalue().encode("utf-8-sig")


def _write_xlsx_table(title: str, headers: List[str], rows: List[List[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append([sanitize_csv_cell(str(col)) if isinstance(col, str) else col for col in row])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _build_orders_rows(
    db: Session,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> Tuple[List[str], List[List[object]]]:
    stmt = select(Order).order_by(Order.created_at.desc())
    if start_date:
        stmt = stmt.where(Order.created_at >= start_date)
    if end_date:
        stmt = stmt.where(Order.created_at <= end_date)
    orders = db.execute(stmt).scalars().all()
    headers = [
        "Order Number",
        "Customer Name",
        "Customer Email",
        "Mobile",
        "Status",
        "Payment Method",
        "Payment Status",
        "Subtotal (INR)",
        "Shipping (INR)",
        "Total (INR)",
        "Created At",
    ]
    rows: List[List[object]] = [
        [
            o.order_number,
            o.customer_name_snapshot,
            o.customer_email_snapshot,
            o.customer_mobile_snapshot,
            o.status,
            o.payment_method,
            o.payment_status,
            float(o.subtotal_inr),
            float(o.shipping_charge_inr),
            float(o.total_inr),
            o.created_at.isoformat(),
        ]
        for o in orders
    ]
    return headers, rows


def export_orders_csv(
    db: Session, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None
) -> bytes:
    """Export sanitized customer order report in CSV format."""
    headers, rows = _build_orders_rows(db, start_date=start_date, end_date=end_date)
    return _write_csv_table(headers, rows)


def export_orders_xlsx(
    db: Session, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None
) -> bytes:
    """Export sanitized customer order report in Excel (.xlsx) format."""
    headers, rows = _build_orders_rows(db, start_date=start_date, end_date=end_date)
    return _write_xlsx_table("Order Report", headers, rows)


def _build_customers_rows(db: Session) -> Tuple[List[str], List[List[object]]]:
    customers = db.execute(
        select(User, CustomerProfile)
        .outerjoin(CustomerProfile, CustomerProfile.user_id == User.id)
        .where(User.user_type == "customer")
        .order_by(User.created_at.desc())
    ).all()
    agg_rows = db.execute(
        select(Order.user_id, func.count(Order.id), func.coalesce(func.sum(Order.total_inr), 0))
        .where(Order.status != "cancelled")
        .group_by(Order.user_id)
    ).all()
    stats = {uid: (int(cnt), Decimal(tot)) for uid, cnt, tot in agg_rows}
    headers = [
        "Customer Name",
        "Email",
        "Mobile",
        "Account Active",
        "Completed Orders",
        "Total Spend (INR)",
        "Registered At",
    ]
    rows: List[List[object]] = []
    for user, prof in customers:
        cnt, spend = stats.get(user.id, (0, Decimal("0.00")))
        rows.append(
            [
                prof.full_name if prof else "Customer",
                user.email,
                prof.mobile_number if prof else "",
                "Yes" if user.is_active else "Suspended",
                cnt,
                float(spend.quantize(Decimal("0.01"))),
                user.created_at.isoformat(),
            ]
        )
    return headers, rows


def export_customers_csv(db: Session) -> bytes:
    """Export strictly sanitized customer summary report in CSV format (no secrets/hashes)."""
    headers, rows = _build_customers_rows(db)
    return _write_csv_table(headers, rows)


def export_customers_xlsx(db: Session) -> bytes:
    """Export strictly sanitized customer summary report in Excel (.xlsx) format."""
    headers, rows = _build_customers_rows(db)
    return _write_xlsx_table("Customer Report", headers, rows)

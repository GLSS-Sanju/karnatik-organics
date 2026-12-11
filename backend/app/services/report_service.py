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

from app.core.security import sanitize_csv_cell
from app.models.order import Order, OrderItem
from app.models.product import Inventory, Product
from app.models.user import CustomerProfile, User
from app.schemas.admin import (
    DashboardOut,
    LowStockAlertOut,
    ProductSalesOut,
    SalesPointOut,
    SalesReportOut,
)
from app.schemas.order import OrderSummaryOut


def _period_bucket(dt: datetime, period_type: str) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if period_type == "monthly":
        return dt.strftime("%Y-%m")
    if period_type == "weekly":
        iso = dt.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return dt.strftime("%Y-%m-%d")


def order_to_summary(order: Order, item_count: int) -> OrderSummaryOut:
    return OrderSummaryOut(
        id=order.id,
        order_number=order.order_number,
        customer_name_snapshot=order.customer_name_snapshot,
        customer_email_snapshot=order.customer_email_snapshot,
        customer_mobile_snapshot=order.customer_mobile_snapshot,
        subtotal_inr=Decimal(order.subtotal_inr),
        shipping_charge_inr=Decimal(order.shipping_charge_inr),
        total_inr=Decimal(order.total_inr),
        status=order.status,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        item_count=item_count,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def build_dashboard_stats(db: Session) -> DashboardOut:
    """Compute admin dashboard KPIs, low-stock alerts, recent orders, and 14-day sales series."""
    total_customers = (
        db.execute(select(func.count(User.id)).where(User.user_type == "customer")).scalar() or 0
    )
    total_products = db.execute(select(func.count(Product.id))).scalar() or 0

    all_orders = db.execute(select(Order).order_by(Order.created_at.desc())).scalars().all()
    total_orders = len(all_orders)
    pending_orders = sum(
        1
        for o in all_orders
        if o.status in ("order_placed", "order_confirmed", "processing", "shipped", "out_for_delivery")
    )
    completed_orders = sum(1 for o in all_orders if o.status == "delivered")
    cancelled_orders = sum(1 for o in all_orders if o.status == "cancelled")
    total_revenue = sum(
        (Decimal(o.total_inr) for o in all_orders if o.status != "cancelled"),
        Decimal("0.00"),
    )

    # Low stock products
    inv_rows = db.execute(
        select(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .where(Inventory.available_quantity <= Inventory.low_stock_threshold)
        .order_by(Inventory.available_quantity.asc())
    ).all()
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

    # Item counts per recent order
    recent_slice = all_orders[:8]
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

    # Daily sales series for the last 14 days
    cutoff = datetime.now(timezone.utc) - timedelta(days=13)
    buckets: Dict[str, Tuple[int, Decimal]] = {}
    for offset in range(14):
        day = (cutoff + timedelta(days=offset)).strftime("%Y-%m-%d")
        buckets[day] = (0, Decimal("0.00"))

    for o in all_orders:
        if o.status == "cancelled":
            continue
        key = _period_bucket(o.created_at, "daily")
        if key in buckets:
            cnt, rev = buckets[key]
            buckets[key] = (cnt + 1, rev + Decimal(o.total_inr))

    sales_overview = [
        SalesPointOut(period=k, orders_count=v[0], revenue_inr=v[1].quantize(Decimal("0.01")))
        for k, v in sorted(buckets.items())
    ]

    return DashboardOut(
        total_customers=int(total_customers),
        total_orders=total_orders,
        total_products=int(total_products),
        total_revenue_inr=total_revenue.quantize(Decimal("0.01")),
        pending_orders=pending_orders,
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        low_stock_count=len(low_stock_products),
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

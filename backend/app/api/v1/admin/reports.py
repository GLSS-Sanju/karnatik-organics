"""Admin sales reports and CSV/Excel exports."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_permission
from app.core.database import get_db
from app.schemas.admin import SalesReportOut
from app.services.report_service import (
    build_sales_report,
    export_customers_csv,
    export_customers_xlsx,
    export_orders_csv,
    export_orders_xlsx,
    export_sales_csv,
    export_sales_xlsx,
)

router = APIRouter(prefix="/admin/reports", tags=["admin-reports"])


@router.get("/sales", response_model=SalesReportOut)
def get_sales_report(
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    _principal: AdminPrincipal = Depends(require_permission("reports.read")),
    db: Session = Depends(get_db),
) -> SalesReportOut:
    """Return aggregated daily/weekly/monthly, product-wise, and status sales analytics."""
    return build_sales_report(db, period_type=period, start_date=start_date, end_date=end_date)


@router.get("/export")
def export_sales_report(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    report_type: str = Query(default="sales", pattern="^(sales|orders|customers)$"),
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    principal: AdminPrincipal = Depends(require_permission("reports.read")),
    db: Session = Depends(get_db),
) -> Response:
    """Download sanitized sales, order, or customer report in CSV or Excel (.xlsx) format."""
    if report_type == "orders":
        if "orders.read" not in principal.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Order read permission required.",
            )
        content = (
            export_orders_xlsx(db, start_date=start_date, end_date=end_date)
            if format == "xlsx"
            else export_orders_csv(db, start_date=start_date, end_date=end_date)
        )
        fname = f"karnatik-orders-{period}"
    elif report_type == "customers":
        if "customers.read" not in principal.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Customer read permission required.",
            )
        content = export_customers_xlsx(db) if format == "xlsx" else export_customers_csv(db)
        fname = "karnatik-customers"
    else:
        report = build_sales_report(db, period_type=period, start_date=start_date, end_date=end_date)
        content = export_sales_xlsx(report) if format == "xlsx" else export_sales_csv(report)
        fname = f"karnatik-sales-{period}"

    media = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if format == "xlsx"
        else "text/csv; charset=utf-8"
    )
    return Response(
        content=content,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{fname}.{format}"',
            "X-Content-Type-Options": "nosniff",
        },
    )

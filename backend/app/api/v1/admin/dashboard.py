"""Admin dashboard KPI and overview analytics endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import AdminPrincipal, require_permission
from app.core.database import get_db
from app.schemas.admin import DashboardOut
from app.services.report_service import build_dashboard_stats

router = APIRouter(prefix="/admin/dashboard", tags=["admin-dashboard"])


@router.get("", response_model=DashboardOut)
def get_admin_dashboard(
    _principal: AdminPrincipal = Depends(require_permission("reports.read")),
    db: Session = Depends(get_db),
) -> DashboardOut:
    """Return operational KPIs, low-stock alerts, recent orders, and 14-day sales chart data."""
    return build_dashboard_stats(db)

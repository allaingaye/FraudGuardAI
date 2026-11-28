from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.dashboard import DashboardSummary
from app.services.dashboard_service import get_summary
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    trend_days: int = Query(default=14, ge=1, le=90),
) -> DashboardSummary:
    """Aggregate KPIs for the analyst dashboard.

    Returns totals, alerts by severity/status, value metrics, a daily trend,
    recent alerts, and the currently active model version.
    """
    return get_summary(db, trend_days=trend_days)

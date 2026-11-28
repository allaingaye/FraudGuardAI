"""Dashboard aggregation queries.

All heavy lifting lives here so the API layer is thin. Each function returns
a dict or Pydantic model ready to serialize â€” no DB objects leak out.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.models.analyst_review import AnalystReview
from app.models.fraud_alert import FraudAlert
from app.models.fraud_prediction import FraudPrediction
from app.models.model_version import ModelVersion
from app.models.transaction import Transaction
from app.schemas.dashboard import (
    ActiveModel,
    AlertSeverityCounts,
    AlertStatusCounts,
    DashboardSummary,
    RecentAlert,
    TrendPoint,
)
from sqlalchemy import func
from sqlalchemy.orm import Session


def _days_ago(days: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=days)


def _start_of_utc_day(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def get_summary(db: Session, *, trend_days: int = 14) -> DashboardSummary:
    # â”€â”€ 1. Totals â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    total_transactions = db.query(Transaction).count()
    total_alerts = db.query(FraudAlert).count()

    confirmed_fraud_count = (
        db.query(AnalystReview).filter(AnalystReview.disposition == "confirmed_fraud").count()
    )
    reviewed_alerts_count = db.query(AnalystReview.alert_id).distinct().count()
    resolution_rate_pct = (
        round((reviewed_alerts_count / total_alerts) * 100, 2) if total_alerts else 0.0
    )

    # â”€â”€ 2. Alerts by severity â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    sev_rows = (
        db.query(FraudAlert.severity, func.count(FraudAlert.id)).group_by(FraudAlert.severity).all()
    )
    sev_map = dict(sev_rows)
    alerts_by_severity = AlertSeverityCounts(
        low=sev_map.get("low", 0),
        medium=sev_map.get("medium", 0),
        high=sev_map.get("high", 0),
    )

    # â”€â”€ 3. Alerts by status â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    status_rows = (
        db.query(FraudAlert.status, func.count(FraudAlert.id)).group_by(FraudAlert.status).all()
    )
    status_map = dict(status_rows)
    alerts_by_status = AlertStatusCounts(
        open=status_map.get("open", 0),
        in_review=status_map.get("in_review", 0),
        resolved=status_map.get("resolved", 0),
    )

    # â”€â”€ 4. Value metrics â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    total_value = db.query(func.coalesce(func.sum(Transaction.amount), 0)).scalar()
    total_transaction_value = Decimal(str(total_value or 0))

    # value at risk = sum of amount for txs with medium or high prediction
    at_risk = (
        db.query(func.coalesce(func.sum(Transaction.amount), 0))
        .join(FraudPrediction, FraudPrediction.transaction_id == Transaction.id)
        .filter(FraudPrediction.risk_band.in_(["medium", "high"]))
        .scalar()
    )
    total_value_at_risk = Decimal(str(at_risk or 0))

    # confirmed fraud value = sum of amount for transactions whose alert was reviewed as confirmed_fraud
    confirmed_value = (
        db.query(func.coalesce(func.sum(Transaction.amount), 0))
        .join(FraudAlert, FraudAlert.transaction_id == Transaction.id)
        .join(AnalystReview, AnalystReview.alert_id == FraudAlert.id)
        .filter(AnalystReview.disposition == "confirmed_fraud")
        .scalar()
    )
    confirmed_fraud_value = Decimal(str(confirmed_value or 0))

    # â”€â”€ 5. Trend (last N days) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    trend: list[TrendPoint] = []
    today = datetime.now(UTC).date()
    start_day = today - timedelta(days=trend_days - 1)

    tx_counts_by_day = dict(
        db.query(
            func.date(Transaction.received_at),
            func.count(Transaction.id),
        )
        .filter(Transaction.received_at >= _start_of_utc_day(start_day))
        .group_by(func.date(Transaction.received_at))
        .all()
    )
    alert_counts_by_day = dict(
        db.query(
            func.date(FraudAlert.created_at),
            func.count(FraudAlert.id),
        )
        .filter(FraudAlert.created_at >= _start_of_utc_day(start_day))
        .group_by(func.date(FraudAlert.created_at))
        .all()
    )

    for offset in range(trend_days):
        day = start_day + timedelta(days=offset)
        trend.append(
            TrendPoint(
                date=day,
                transactions=int(tx_counts_by_day.get(day, 0)),
                alerts=int(alert_counts_by_day.get(day, 0)),
            )
        )

    # â”€â”€ 6. Recent alerts â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    recent_rows = db.query(FraudAlert).order_by(FraudAlert.created_at.desc()).limit(5).all()
    recent_alerts = [
        RecentAlert(
            id=str(a.id),
            severity=a.severity,
            status=a.status,
            reason_codes=list(a.reason_codes or []),
            created_at=a.created_at.isoformat(),
        )
        for a in recent_rows
    ]

    # â”€â”€ 7. Active model â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    active = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()
    active_model = (
        ActiveModel(
            version=active.version,
            feature_schema_version=active.feature_schema_version,
            trained_at=active.trained_at.isoformat(),
        )
        if active
        else None
    )

    return DashboardSummary(
        total_transactions=total_transactions,
        total_alerts=total_alerts,
        confirmed_fraud_count=confirmed_fraud_count,
        reviewed_alerts_count=reviewed_alerts_count,
        resolution_rate_pct=resolution_rate_pct,
        alerts_by_severity=alerts_by_severity,
        alerts_by_status=alerts_by_status,
        total_transaction_value=str(total_transaction_value),
        total_value_at_risk=str(total_value_at_risk),
        confirmed_fraud_value=str(confirmed_fraud_value),
        trend_days=trend_days,
        trend=trend,
        recent_alerts=recent_alerts,
        active_model=active_model,
    )

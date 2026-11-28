from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class AlertSeverityCounts(BaseModel):
    low: int = 0
    medium: int = 0
    high: int = 0


class AlertStatusCounts(BaseModel):
    open: int = 0
    in_review: int = 0
    resolved: int = 0


class TrendPoint(BaseModel):
    date: date
    transactions: int
    alerts: int


class RecentAlert(BaseModel):
    id: str
    severity: str
    status: str
    reason_codes: list[str]
    created_at: str


class ActiveModel(BaseModel):
    version: str
    feature_schema_version: str
    trained_at: str


class DashboardSummary(BaseModel):
    # Totals
    total_transactions: int
    total_alerts: int
    confirmed_fraud_count: int
    reviewed_alerts_count: int
    resolution_rate_pct: float

    # Totals by category
    alerts_by_severity: AlertSeverityCounts
    alerts_by_status: AlertStatusCounts

    # Value metrics (strings for precision — Decimal -> str)
    total_transaction_value: str
    total_value_at_risk: str
    confirmed_fraud_value: str

    # Trend (last N days)
    trend_days: int
    trend: list[TrendPoint]

    # Recent context
    recent_alerts: list[RecentAlert]
    active_model: ActiveModel | None

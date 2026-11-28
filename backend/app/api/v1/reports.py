import csv
import io
from datetime import datetime

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.customer import Customer
from app.models.fraud_alert import FraudAlert
from app.models.fraud_prediction import FraudPrediction
from app.models.transaction import Transaction
from app.models.user import User
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(prefix="/reports", tags=["reports"])

CSV_COLUMNS = [
    "transaction_id",
    "external_transaction_id",
    "customer_reference",
    "amount",
    "currency",
    "transaction_type",
    "occurred_at",
    "risk_score",
    "risk_band",
    "prediction",
    "alert_id",
    "alert_status",
]


@router.get("/transactions.csv")
def export_transactions_csv(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    risk_band: str | None = Query(default=None),
    customer_reference: str | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=10000),
) -> StreamingResponse:
    """Export filtered transactions as CSV (max 10k rows)."""
    stmt = (
        select(Transaction, FraudPrediction, FraudAlert, Customer)
        .join(Customer, Customer.id == Transaction.customer_id)
        .outerjoin(FraudPrediction, FraudPrediction.transaction_id == Transaction.id)
        .outerjoin(FraudAlert, FraudAlert.transaction_id == Transaction.id)
        .order_by(Transaction.occurred_at.desc())
    )

    if start_date:
        stmt = stmt.where(Transaction.occurred_at >= start_date)
    if end_date:
        stmt = stmt.where(Transaction.occurred_at <= end_date)
    if risk_band:
        stmt = stmt.where(FraudPrediction.risk_band == risk_band)
    if customer_reference:
        stmt = stmt.where(Customer.external_reference == customer_reference)

    stmt = stmt.limit(limit)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)

    for tx, pred, alert, cust in db.execute(stmt).all():
        writer.writerow(
            [
                str(tx.id),
                tx.external_transaction_id,
                cust.external_reference,
                f"{tx.amount:.2f}",
                tx.currency,
                tx.transaction_type,
                tx.occurred_at.isoformat(),
                f"{pred.risk_score:.2f}" if pred else "",
                pred.risk_band if pred else "",
                pred.prediction if pred else "",
                str(alert.id) if alert else "",
                alert.status if alert else "",
            ]
        )

    buffer.seek(0)
    filename = f"transactions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

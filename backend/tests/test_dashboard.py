import uuid
from datetime import UTC, datetime

import pytest
from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.ml.inference import inference
from app.models.user import User
from fastapi.testclient import TestClient


@pytest.fixture(scope="session", autouse=True)
def _ensure_model_loaded():
    if not inference.is_loaded:
        inference.load()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _ensure_user(email: str, password: str, role: str) -> User:
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if user is None:
            user = User(
                email=email,
                password_hash=hash_password(password),
                role=role,
                is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        return user
    finally:
        db.close()


def _token(email: str, password: str, role: str) -> str:
    user = _ensure_user(email, password, role)
    return create_access_token(str(user.id), {"role": user.role})


@pytest.fixture
def admin_headers():
    return {
        "Authorization": f"Bearer {_token('t_dash_admin@example.com', 'TestPass123!', 'admin')}"
    }


def _create_tx(client, headers, *, amount="100.00", currency="USD", hour=14, customer="CUST-DASH"):
    payload = {
        "external_transaction_id": f"TX-DASH-{uuid.uuid4().hex[:8]}",
        "customer_reference": customer,
        "amount": amount,
        "currency": currency,
        "transaction_type": "card_payment",
        "merchant_reference": "MERCH-DASH",
        "occurred_at": datetime(2026, 11, 8, hour, 0, tzinfo=UTC).isoformat(),
        "context": {"country": "US", "device_reference": f"DEV-{uuid.uuid4().hex[:6]}"},
    }
    return client.post(
        "/api/v1/transactions",
        headers={**headers, "Idempotency-Key": uuid.uuid4().hex},
        json=payload,
    )


def test_dashboard_requires_auth(client):
    r = client.get("/api/v1/dashboard/summary")
    assert r.status_code == 401


def test_dashboard_summary_shape(client, admin_headers):
    _create_tx(client, admin_headers)
    r = client.get("/api/v1/dashboard/summary", headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()

    # Required keys
    for key in [
        "total_transactions",
        "total_alerts",
        "confirmed_fraud_count",
        "reviewed_alerts_count",
        "resolution_rate_pct",
        "alerts_by_severity",
        "alerts_by_status",
        "total_transaction_value",
        "total_value_at_risk",
        "confirmed_fraud_value",
        "trend_days",
        "trend",
        "recent_alerts",
        "active_model",
    ]:
        assert key in body, f"missing key {key}"

    assert body["total_transactions"] >= 1
    assert isinstance(body["trend"], list)
    assert body["trend_days"] == 14
    assert len(body["trend"]) == 14
    assert body["active_model"]["version"] == "fraud-model-bootstrap-1.0"

    # Severity/status shapes
    for k in ["low", "medium", "high"]:
        assert k in body["alerts_by_severity"]
    for k in ["open", "in_review", "resolved"]:
        assert k in body["alerts_by_status"]


def test_dashboard_trend_days_param(client, admin_headers):
    r = client.get("/api/v1/dashboard/summary?trend_days=7", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["trend_days"] == 7
    assert len(body["trend"]) == 7


def test_dashboard_trend_days_invalid(client, admin_headers):
    r = client.get("/api/v1/dashboard/summary?trend_days=0", headers=admin_headers)
    assert r.status_code == 422
    r = client.get("/api/v1/dashboard/summary?trend_days=91", headers=admin_headers)
    assert r.status_code == 422


def test_dashboard_reflects_new_transactions(client, admin_headers):
    r1 = client.get("/api/v1/dashboard/summary", headers=admin_headers)
    before = r1.json()["total_transactions"]

    _create_tx(client, admin_headers)
    _create_tx(client, admin_headers)

    r2 = client.get("/api/v1/dashboard/summary", headers=admin_headers)
    after = r2.json()["total_transactions"]
    assert after == before + 2


def test_csv_export_requires_auth(client):
    r = client.get("/api/v1/reports/transactions.csv")
    assert r.status_code == 401


def test_csv_export_returns_csv(client, admin_headers):
    _create_tx(client, admin_headers)

    r = client.get("/api/v1/reports/transactions.csv", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers.get("content-disposition", "")

    lines = r.text.strip().split("\n")
    assert len(lines) >= 2  # header + at least one row

    header = lines[0]
    for col in ["transaction_id", "external_transaction_id", "amount", "risk_band"]:
        assert col in header


def test_csv_export_filter_by_risk_band(client, admin_headers):
    # Create a high-risk transaction
    payload = {
        "external_transaction_id": f"TX-HIGH-{uuid.uuid4().hex[:8]}",
        "customer_reference": "CUST-CSV-HIGH",
        "amount": "12000.00",
        "currency": "JPY",
        "transaction_type": "cash_withdrawal",
        "merchant_reference": "ATM",
        "occurred_at": datetime(2026, 11, 8, 2, 0, tzinfo=UTC).isoformat(),
        "context": {"country": "JP", "device_reference": "DEV-NEW"},
    }
    client.post(
        "/api/v1/transactions",
        headers={**admin_headers, "Idempotency-Key": uuid.uuid4().hex},
        json=payload,
    )

    r = client.get(
        "/api/v1/reports/transactions.csv?risk_band=high",
        headers=admin_headers,
    )
    assert r.status_code == 200
    lines = r.text.strip().split("\n")
    # Every data row should say "high"
    for line in lines[1:]:
        assert ",high," in line or line.endswith(",high") or ",high," in line + ","


def test_csv_export_respects_limit(client, admin_headers):
    r = client.get(
        "/api/v1/reports/transactions.csv?limit=1",
        headers=admin_headers,
    )
    assert r.status_code == 200
    lines = r.text.strip().split("\n")
    # header + at most 1 data row
    assert len(lines) <= 2

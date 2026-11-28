# FraudGuard AI

![CI](https://github.com/allaingaye/FraudGuardAI/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-336791)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Coverage](https://img.shields.io/badge/Coverage-87%25-brightgreen)
![Tests](https://img.shields.io/badge/Tests-60%20passing-success)

**FraudGuard AI** is a financial fraud detection platform built with FastAPI, PostgreSQL, scikit-learn, XGBoost, and React.

It demonstrates an end-to-end fraud detection workflow: transaction ingestion, rule-based and machine learning risk scoring, alert generation, analyst review, and audit logging.

The project uses the UCI Credit Card Fraud dataset for research evaluation, with XGBoost achieving a **PR-AUC of 0.8812**.

> A portfolio project demonstrating backend engineering, machine learning, financial fraud detection, and deployable software architecture.

---

## Table of Contents

- [Features](#features)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Technology Stack](#technology-stack)
- [Quick Start](#quick-start)
- [Demo: Submit a Transaction](#demo-submit-a-transaction)
- [Machine Learning](#machine-learning)
- [API Reference](#api-reference)
- [User Roles](#user-roles)
- [Database Schema](#database-schema)
- [Testing](#testing)
- [Linting and Formatting](#linting-and-formatting)
- [CI/CD](#cicd)
- [Repository Structure](#repository-structure)
- [Development](#development)
- [Known Limitations](#known-limitations)
- [What This Project Is Not](#what-this-project-is-not)
- [Author](#author)
- [License](#license)
- [Acknowledgments](#acknowledgments)

---

## Features

### Transaction Processing
- REST API for transaction ingestion.
- Request validation using Pydantic.
- Idempotent transaction submission.
- PostgreSQL persistence.
- Transaction feature engineering.

### Fraud Detection
- Hybrid rule-based and machine learning scoring.
- Configurable fraud rules.
- Risk scores ranging from 0 to 100.
- Risk classification into risk bands.
- Fraud probability estimation.
- Model version tracking.

### Alert Management
- Automatic alert generation for medium- and high-risk transactions.
- Alert listing and detailed inspection.
- Alert status and severity updates.
- Analyst reviews and investigation dispositions.
- Audit trail for sensitive actions.

### Security and Access Control
- JWT authentication.
- Role-based access control (RBAC).
- Separate administrator, analyst, and auditor permissions.
- Idempotency protection against duplicate transaction submissions.

### Dashboard and Reporting
- Dashboard KPIs and trends.
- Transaction and alert inspection.
- Filtered CSV report exports.
- Audit log access.

### Engineering and Deployment
- Docker and Docker Compose.
- PostgreSQL-backed tests.
- Alembic database migrations.
- GitHub Actions CI pipeline.
- Ruff linting and formatting.
- Pre-commit hooks.
- OpenAPI documentation.

---

## How It Works

The transaction processing workflow:

1. A transaction is submitted to the API.
2. The API validates the request and checks its idempotency key.
3. The transaction is persisted.
4. Features are generated for fraud detection.
5. The rule engine and machine learning model evaluate the transaction.
6. The risk scorer combines the model and rule scores.
7. The prediction is stored.
8. A medium- or high-risk transaction generates an alert.
9. An analyst reviews the alert and records a disposition.
10. Sensitive actions are recorded in the audit trail.

**Risk scoring formula:**

The scoring system combines machine learning and rule-based signals:

- 70% machine learning score
- 30% rule-based score

The resulting risk score is normalized to a range of 0–100.

---

## Architecture

```text
Transaction Source
       |
       | POST /api/v1/transactions
       v
+--------------------------------------+
| FastAPI                              |
| JWT Authentication + RBAC            |
| Request Validation + Idempotency     |
+------------------+-------------------+
                   |
                   v
+--------------------------------------+
| Transaction Service                  |
| Atomic Database Transaction          |
+------------------+-------------------+
                   |
          +--------+--------+
          |                 |
          v                 v
+----------------+  +------------------+
| Rule Engine    |  | ML Inference     |
| 4 Fraud Rules  |  | XGBoost/Logistic |
+--------+-------+  +--------+---------+
         |                   |
         +---------+---------+
                   |
                   v
+--------------------------------------+
| Risk Scorer                          |
| 70% ML + 30% Rules                   |
| Risk Score: 0–100                    |
+------------------+-------------------+
                   |
                   v
+--------------------------------------+
| PostgreSQL                           |
| - Transaction                        |
| - Fraud Prediction                   |
| - Alert (if medium or high risk)     |
| - Audit Entry                        |
+------------------+-------------------+
                   |
                   v
+--------------------------------------+
| React Dashboard                      |
| Alert Review + Reports               |
+--------------------------------------+
```

### Application Services

| Component | Technology | Purpose |
|---|---|---|
| API | FastAPI 0.115, Pydantic v2 | HTTP endpoints and validation |
| Database | PostgreSQL 17 | Transactions, users, alerts, and audit records |
| ORM and migrations | SQLAlchemy 2.0, Alembic | Database models and versioned schema |
| Machine learning | scikit-learn, XGBoost, joblib | Feature processing and fraud inference |
| Cache | Redis 7 | Optional transaction velocity counters |
| Frontend | React, TypeScript, Vite | Fraud monitoring dashboard |

---

## Technology Stack

### Backend
- Python 3.12
- FastAPI 0.115
- Pydantic v2
- SQLAlchemy 2.0
- Alembic
- PostgreSQL 17
- Redis 7
- scikit-learn 1.5
- XGBoost 2.1
- joblib
- passlib
- bcrypt
- python-jose (JWT)

### Frontend
- React 18
- TypeScript
- Vite
- Recharts
- TailwindCSS

### Infrastructure and Quality
- Docker
- Docker Compose
- GitHub Actions
- pytest
- httpx
- Ruff
- pre-commit

---

## Quick Start

### Prerequisites

Install the following:

- Docker Desktop
- Python 3.12 or later

### 1. Clone the repository

```bash
git clone https://github.com/allaingaye/FraudGuardAI.git
cd FraudGuardAI
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Update the environment variables in `.env` if necessary.

### 3. Start the application

```bash
docker compose up -d
```

### 4. Wait for the backend to become healthy

```bash
until curl -s http://localhost:8001/health > /dev/null; do
    sleep 1
done
```

### 5. Apply database migrations

```bash
docker compose exec backend alembic upgrade head
```

### 6. Train the bootstrap model

```bash
docker compose exec backend python -m app.ml.train_bootstrap
```

### 7. Seed demo users

```bash
docker compose exec backend python -m app.utils.seed
```

### 8. Access the application

| Service | URL |
|---|---|
| Frontend | http://localhost:3001 |
| API documentation | http://localhost:8001/docs |
| API health | http://localhost:8001/health |

### Demo Accounts

| Email | Password | Role |
|---|---|---|
| admin@fraudguard.example.com | AdminPass123! | Admin |
| analyst@fraudguard.example.com | AnalystPass123! | Analyst |
| auditor@fraudguard.example.com | AuditorPass123! | Auditor |

**Important:** These are development demo credentials. Do not use them in a production deployment.

### Login Example

```bash
curl -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@fraudguard.example.com",
    "password": "AdminPass123!"
  }'
```

---

## Demo: Submit a Transaction

The following example submits a suspicious transaction and demonstrates the fraud detection workflow.

### 1. Authenticate

```bash
TOKEN=$(curl -s -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@fraudguard.example.com",
    "password": "AdminPass123!"
  }' | jq -r .access_token)
```

### 2. Submit a transaction

```bash
curl -X POST http://localhost:8001/api/v1/transactions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: demo-$(date +%s)" \
  -H "Content-Type: application/json" \
  -d '{
    "external_transaction_id": "TX-DEMO-001",
    "customer_reference": "CUST-DEMO-001",
    "amount": "15000.00",
    "currency": "USD",
    "transaction_type": "cash_withdrawal",
    "occurred_at": "2026-11-08T02:00:00Z",
    "context": {
      "country": "US",
      "device_reference": "DEV-NEW"
    }
  }'
```

### 3. Expected response

The following is an illustrative response from the documented demo scenario:

```json
{
  "transaction_id": "...",
  "risk_band": "high",
  "risk_score": 94.5,
  "fraud_probability": 0.98,
  "rule_hits": [
    {
      "reason_code": "UNUSUAL_AMOUNT",
      "risk_points": 30
    },
    {
      "reason_code": "NIGHT_TRANSACTION",
      "risk_points": 10
    },
    {
      "reason_code": "NEW_DEVICE",
      "risk_points": 20
    }
  ],
  "alert_id": "...",
  "alert_severity": "high",
  "model_version": "fraud-model-bootstrap-1.0",
  "replayed": false
}
```

The transaction is scored, and an alert is created for analyst review.

### 4. Inspect the alert

List alerts:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8001/api/v1/alerts
```

Retrieve alert details:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8001/api/v1/alerts/<alert_id>
```

### 5. Review the alert

Authenticate as an analyst:

```bash
ANALYST_TOKEN=$(curl -s -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "analyst@fraudguard.example.com",
    "password": "AnalystPass123!"
  }' | jq -r .access_token)
```

Submit an analyst review:

```bash
curl -X POST http://localhost:8001/api/v1/alerts/<alert_id>/reviews \
  -H "Authorization: Bearer $ANALYST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "disposition": "confirmed_fraud",
    "notes": "Customer confirmed unauthorized"
  }'
```

---

## Machine Learning

### Dataset

The research model uses the UCI Credit Card Fraud dataset.

| Property | Value |
|---|---|
| Transactions | 284,807 |
| Fraud rate | 0.172% |
| Dataset source | UCI Credit Card Fraud |
| Research features | 33 UCI features, including 28 PCA features |

### Model Evaluation

| Model | PR-AUC |
|---|---:|
| Logistic Regression | 0.7237 |
| Random Forest | 0.8523 |
| XGBoost | 0.8812 |

XGBoost achieved the best PR-AUC among the evaluated models.

See [`docs/model_evaluation.md`](docs/model_evaluation.md) for the full metrics, confusion matrix, and threshold-tuning rationale.

### Why PR-AUC?

Fraud detection is an imbalanced classification problem.

A model that predicts every transaction as legitimate would achieve approximately 99.83% accuracy while detecting no fraud.

PR-AUC provides a more informative evaluation of the precision-recall trade-off for this dataset.

### Live Model vs. Research Model

The project separates two models to avoid misleading performance claims.

| Model | Purpose | Features |
|---|---|---|
| `fraud-model-bootstrap-1.0` | Live transaction scoring | 8 semantic features available at API time |
| `fraud-model-uci-research-1.0` | Research benchmark | 33 UCI PCA features |

The research model requires features that are not currently available in live transaction requests. Its benchmark performance should not be interpreted as the performance of the live scoring pipeline.

The live bootstrap model is trained on synthetic data. Production deployment would require retraining using real transaction history and labeled fraud outcomes.

### Reproduce the Research Model

Download the dataset from Kaggle:

```bash
kaggle datasets download \
  -d mlg-ulb/creditcardfraud \
  -p backend/data/ \
  --unzip
```

Train the model:

```bash
docker compose exec backend python -m app.ml.train_uci
```

The training process takes approximately 2–4 minutes, and the dataset download is approximately 144 MB.

---

## API Reference

All API endpoints are available under:

```text
/api/v1
```

Interactive OpenAPI documentation:

http://localhost:8001/docs

### Authentication

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/auth/login` | Public | Authenticate and issue JWT |
| GET | `/auth/me` | Any authenticated user | Retrieve current user |

### Transactions

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/transactions` | Admin, Analyst | Ingest and score a transaction |
| GET | `/transactions` | Any authenticated user | Paginated transaction list |

### Alerts

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/alerts` | Any authenticated user | List alerts with filtering |
| GET | `/alerts/{id}` | Any authenticated user | Retrieve alert details and reviews |
| PATCH | `/alerts/{id}` | Admin, Analyst | Update alert status, severity, or assignee |
| POST | `/alerts/{id}/reviews` | Analyst | Submit disposition and notes |

### Dashboard and Reports

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/dashboard/summary` | Any authenticated user | KPIs, trends, and value metrics |
| GET | `/reports/transactions.csv` | Any authenticated user | Export filtered transactions |

### Health

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/health` | Public | Liveness and model version |

### Idempotency

Transaction submission requires an `Idempotency-Key` header between 8 and 128 characters.

- Repeated requests with the same key return the original response with `replayed: true`.
- Reusing the same key with a different payload returns `409 Conflict`.

This prevents duplicate transaction processing when clients retry requests.

---

## User Roles

The application implements role-based access control.

| Role | Permissions | Restrictions |
|---|---|---|
| Admin | Configure rules, manage users, view metrics, inspect audit logs, update alerts | Cannot submit analyst reviews |
| Analyst | View alerts, submit reviews, update alerts | Cannot manage users |
| Auditor | Read transactions, alerts, audit logs, and reports | Cannot modify records |

All sensitive state changes are recorded in `audit_logs`, including:

- `actor_user_id`
- `action`
- `before_json`
- `after_json`
- `reason`

---

## Database Schema

| Table | Purpose |
|---|---|
| `users` | Authentication and role management |
| `customers` | External customer references without PII |
| `transactions` | Ingested transactions and unique idempotency keys |
| `fraud_predictions` | Model outputs, model versions, and feature schema versions |
| `fraud_rules` | Configurable fraud detection rules |
| `fraud_alerts` | Investigation queue and alert state |
| `analyst_reviews` | Fraud dispositions and review notes |
| `audit_logs` | Append-only record of sensitive actions |
| `model_versions` | Model registry with checksums and metrics |

---

## Testing

The project includes 60 tests with 87% code coverage.

Tests run against a real PostgreSQL service container in CI.

### Run the Full Test Suite

```bash
docker compose exec backend pytest tests/ -v
```

### Run Tests with Coverage

```bash
docker compose exec backend pytest tests/ \
  --cov=app \
  --cov-report=term-missing
```

### Run Specific Test Modules

```bash
docker compose exec backend pytest tests/test_auth.py -v

docker compose exec backend pytest tests/test_fraud_logic.py -v

docker compose exec backend pytest tests/test_transactions.py -v

docker compose exec backend pytest tests/test_alerts.py -v

docker compose exec backend pytest tests/test_dashboard.py -v

docker compose exec backend pytest tests/test_ml_uci.py -v
```

---

## Linting and Formatting

The project uses Ruff for linting and formatting.

### Check Code Quality

```bash
docker compose exec backend ruff check app tests

docker compose exec backend ruff format --check app tests
```

### Automatically Fix Issues

```bash
docker compose exec backend ruff check --fix app tests

docker compose exec backend ruff format app tests
```

### Pre-commit Hooks

The repository includes `.pre-commit-config.yaml`.

Hooks check:

- Trailing whitespace.
- End-of-file newlines.
- YAML, TOML, and JSON validity.
- Private key detection.
- Ruff linting and formatting.

Install the hooks:

```bash
pip install pre-commit
pre-commit install
```

---

## CI/CD

Every push to `main` runs three GitHub Actions jobs.

| Job | Purpose |
|---|---|
| Lint | Ruff style and import checks |
| Test | pytest against a PostgreSQL service container |
| Docker Build | Verify backend and frontend images build from a clean state |

The CI pipeline enforces a minimum coverage threshold of 80%.

Current documented coverage: **87%**.

The CI badge at the top of this README updates automatically.

---

## Repository Structure

```text
FraudGuardAI/
├── .github/
│   └── workflows/
│       └── ci.yml
├── .pre-commit-config.yaml
├── .gitignore
├── .env.example
├── docker-compose.yml
├── README.md
├── docs/
│   └── model_evaluation.md
├── backend/
│   ├── Dockerfile
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── security.py
│   │   ├── db/
│   │   │   ├── session.py
│   │   │   └── base.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── ml/
│   │   │   ├── features
│   │   │   ├── inference
│   │   │   └── training
│   │   ├── api/
│   │   │   ├── deps.py
│   │   │   └── v1/
│   │   │       ├── auth
│   │   │       ├── transactions
│   │   │       ├── alerts
│   │   │       ├── dashboard
│   │   │       └── reports
│   │   └── utils/
│   │       └── seed.py
│   └── tests/
└── frontend/
    └── React + TypeScript + Vite
```

---

## Development

### Add a Database Migration

1. Edit the relevant model in `backend/app/models/`.
2. Generate a migration:

```bash
docker compose exec backend \
  alembic revision --autogenerate -m "add new field"
```

3. Review the generated file in `backend/alembic/versions/`.
4. Apply the migration:

```bash
docker compose exec backend alembic upgrade head
```

### Retrain the Live Model

```bash
docker compose exec backend python -m app.ml.train_bootstrap
```

### Reset the Database

**Warning:** This destroys all database data.

```bash
docker compose down -v
docker compose up -d

docker compose exec backend alembic upgrade head

docker compose exec backend python -m app.ml.train_bootstrap

docker compose exec backend python -m app.utils.seed
```

---

## Known Limitations

### Synthetic Live Model

The bootstrap model is trained on synthetic data.

A production system would need to retrain using real transaction history and labeled fraud outcomes.

### Separate Research Model

The UCI research model requires V1–V28 PCA features that are not currently available in live transactions.

See [`docs/model_evaluation.md`](docs/model_evaluation.md) for the research evaluation.

### No Real Payment Integration

FraudGuard AI is a prototype. It does not connect to a real payment gateway.

### Single-instance ML Inference

The model is loaded into memory for each process.

A production deployment could use a dedicated feature server such as Feast or Tecton.

### No Real-time Streaming

Transactions are ingested over HTTP.

A production system handling high-throughput streams could use Kafka.

---

## What This Project Is Not

FraudGuard AI is:

- Not a real payment processor. No money moves through the application.
- Not a regulated financial service. It has no compliance certifications.
- Not a production banking system. It uses no real customer data or PII.
- Not a guarantee that fraud will be detected. Machine learning predictions are signals, not proof.

It is a decision-support prototype demonstrating software engineering, machine learning, fintech domain awareness, and deployability.

It is not a substitute for approved banking policies and payment infrastructure.

---

## Author

**Lucien Allangaye**

[GitHub](https://github.com/allaingaye)

Built as a portfolio project demonstrating end-to-end fraud detection engineering, including API design, machine learning pipelines, imbalanced classification, alert workflows, audit trails, and CI/CD.

---

## License

MIT License — free to use, learn from, and fork.

---

## Acknowledgments

- [UCI Machine Learning Repository](https://archive.ics.uci.edu/) — Credit Card Fraud dataset
- [Kaggle](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) — `mlg-ulb/creditcardfraud`
- Dal Pozzolo et al. (2015) — *Learned lessons in credit card fraud detection from a practitioner perspective*

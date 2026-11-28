$path = "$PWD\README.md"
$content = @'
# FraudGuard AI

![CI](https://github.com/allaingaye/FraudGuardAI/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-336791)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED)
![Coverage](https://img.shields.io/badge/coverage-87%25-brightgreen)
![Tests](https://img.shields.io/badge/tests-60%20passing-success)

**Financial fraud detection platform** - FastAPI + PostgreSQL + scikit-learn + XGBoost + React.

End-to-end pipeline: transactions are ingested, scored by a hybrid rule engine + ML model, given a risk band, and surfaced as alerts for analyst review. Every action is audited. XGBoost model achieves **PR-AUC 0.88** on 284,807 real UCI transactions.

---

## What it does
Transaction posted -> API validates -> idempotency check -> persist
-> feature engineering -> rule engine + ML model
-> risk score (0-100) -> alert if medium/high
-> analyst reviews -> disposition -> audit trail

**One-line pitch:** a small but credible version of the fraud detection tech used by banks - with honest ML metrics, real alert workflow, and green CI.

---

## Quick Start

**Prerequisites:** Docker Desktop, Python 3.12+

```bash
# 1. Clone
git clone https://github.com/allaingaye/FraudGuardAI.git
cd FraudGuardAI

# 2. Configure
cp .env.example .env

# 3. Start stack
docker compose up -d

# 4. Wait for healthy (poll loop)
until curl -s http://localhost:8001/health > /dev/null; do sleep 1; done

# 5. Apply migrations + train bootstrap model + seed users
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.ml.train_bootstrap
docker compose exec backend python -m app.utils.seed
Then open:

API docs: http://localhost:8001/docs

Frontend: http://localhost:3001

Health: http://localhost:8001/health

Test login:
curl -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@fraudguard.example.com","password":"AdminPass123!"}'
  Seed users:

Email	Password	Role
admin@fraudguard.example.com	AdminPass123!	Admin (full access)
analyst@fraudguard.example.com	AnalystPass123!	Analyst (review alerts)
auditor@fraudguard.example.com	AuditorPass123!	Auditor (read-only)

Demo - submit a transaction
# Login
TOKEN=$(curl -s -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@fraudguard.example.com","password":"AdminPass123!"}' \
  | jq -r .access_token)

# Submit a suspicious transaction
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
    "context": {"country": "US", "device_reference": "DEV-NEW"}
  }'

  Expected response:
  {
  "transaction_id": "...",
  "risk_band": "high",
  "risk_score": 94.5,
  "fraud_probability": 0.98,
  "rule_hits": [
    {"reason_code": "UNUSUAL_AMOUNT", "risk_points": 30},
    {"reason_code": "NIGHT_TRANSACTION", "risk_points": 10},
    {"reason_code": "NEW_DEVICE", "risk_points": 20}
  ],
  "alert_id": "...",
  "alert_severity": "high",
  "model_version": "fraud-model-bootstrap-1.0",
  "replayed": false
}
An alert was created. Inspect it:

# List alerts
curl -H "Authorization: Bearer $TOKEN" http://localhost:8001/api/v1/alerts

# Get detail
curl -H "Authorization: Bearer $TOKEN" http://localhost:8001/api/v1/alerts/<alert_id>

# Review it (analyst only)
ANALYST_TOKEN=$(curl -s -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"analyst@fraudguard.example.com","password":"AnalystPass123!"}' \
  | jq -r .access_token)

curl -X POST http://localhost:8001/api/v1/alerts/<alert_id>/reviews \
  -H "Authorization: Bearer $ANALYST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"disposition": "confirmed_fraud", "notes": "Customer confirmed unauthorized"}'

Machine Learning
Trained on the UCI Credit Card Fraud dataset
(284,807 real transactions, 0.172% fraud rate).

Model	PR-AUC
LogisticRegression	0.7237
RandomForest	0.8523
XGBoost (best)	0.8812
See docs/model_evaluation.md for full metrics, confusion matrix, and threshold tuning rationale.

Why PR-AUC, not accuracy: a model predicting "never fraud" gets 99.83% accuracy and detects zero fraud. PR-AUC captures the precision/recall trade-off honestly for imbalanced data.

Two models, honestly separated:

fraud-model-bootstrap-1.0 -> live scoring (8 semantic features available at API time)

fraud-model-uci-research-1.0 -> research benchmark (33 UCI PCA features, not usable live without a feature store)

Reproduce the research model:
# Download 144MB dataset from Kaggle (one-time)
kaggle datasets download -d mlg-ulb/creditcardfraud -p backend/data/ --unzip

# Train (2-4 minutes)
docker compose exec backend python -m app.ml.train_uci

+-----------------+
|  Transaction    |
|  Source (API)   |
+--------+--------+
         | POST /api/v1/transactions
         v
+-------------------------------------------------+
|  FastAPI  (JWT + RBAC + idempotency)            |
+--------------------+----------------------------+
                     |
                     v
     +-------------------------------+
     |  Transaction Service          |
     |  (one atomic DB transaction)  |
     +---+-----------------------+---+
         |                       |
         v                       v
  +------------+         +--------------+
  | Rule       |         | ML Inference |
  | Engine     |         | (XGBoost/    |
  | (4 rules)  |         |  Logistic)   |
  +-----+------+         +------+-------+
        |                       |
        +----------+------------+
                   v
          +------------------+
          | Risk Scorer      |
          | 70% ML + 30% rule|
          | -> 0-100 score   |
          +--------+---------+
                   v
          +------------------+
          | Persist          |
          | - transaction    |
          | - prediction     |
          | - alert (if med+)|
          | - audit entry    |
          +------------------+

Services:

Component	Technology	Purpose
API	FastAPI 0.115 + Pydantic v2	HTTP + validation + OpenAPI
Database	PostgreSQL 17	Transactions, users, alerts, audit
ORM/Migrations	SQLAlchemy 2.0 + Alembic	Versioned schema
ML	scikit-learn + XGBoost + joblib	Features + classifier
Cache	Redis 7	Optional (velocity counters)
Frontend	React + TypeScript + Vite	Dashboard
API Reference
All endpoints under /api/v1. Full OpenAPI at /docs.

Method	Path	Auth	Purpose
POST	/auth/login	Public	JWT issuance
GET	/auth/me	Any	Current user
POST	/transactions	Admin/Analyst	Ingest + score (idempotent)
GET	/transactions	Any	Paginated list
GET	/alerts	Any	Paginated list (filter by status/severity)
GET	/alerts/{id}	Any	Full detail + reviews
PATCH	/alerts/{id}	Admin/Analyst	Update status/severity/assignee
POST	/alerts/{id}/reviews	Analyst	Submit disposition + notes
GET	/dashboard/summary	Any	KPIs + trends + value metrics
GET	/reports/transactions.csv	Any	Filtered CSV export
GET	/health	Public	Liveness + model version
Idempotency: POST /transactions requires Idempotency-Key header (8-128 chars). Replays return the original response with replayed: true. Same key + different payload = 409 Conflict.

Roles
Role	Can do	Cannot do
Admin	Configure rules, manage users, view metrics, inspect audit, update alerts	Submit reviews (analyst-only)
Analyst	View alerts, submit reviews, update alerts	Manage users
Auditor	Read transactions, alerts, audit logs, reports	Modify anything
All state changes write to audit_logs with actor_user_id, action, before_json, after_json, reason.

Testing
# Full suite
docker compose exec backend pytest tests/ -v

# With coverage
docker compose exec backend pytest tests/ --cov=app --cov-report=term-missing

# Specific areas
docker compose exec backend pytest tests/test_auth.py -v
docker compose exec backend pytest tests/test_fraud_logic.py -v
docker compose exec backend pytest tests/test_transactions.py -v
docker compose exec backend pytest tests/test_alerts.py -v
docker compose exec backend pytest tests/test_dashboard.py -v
docker compose exec backend pytest tests/test_ml_uci.py -v
60 tests, 87% coverage. Tests run against a real Postgres service container in CI.

Linting & formatting
# Check
docker compose exec backend ruff check app tests
docker compose exec backend ruff format --check app tests

# Auto-fix
docker compose exec backend ruff check --fix app tests
docker compose exec backend ruff format app tests
Pre-commit hooks (.pre-commit-config.yaml) run on every commit:

trailing whitespace removal

end-of-file newline

YAML/TOML/JSON validation

private key detection

ruff lint + format

Install:

pip install pre-commit
pre-commit install

CI/CD
Every push to main runs 3 jobs on GitHub Actions:

Lint (ruff) - style + import checks

Test (pytest + Postgres) - 60 tests against real Postgres service container

Docker build - verifies backend + frontend images build from clean state

Coverage gate: 80% minimum (currently 87%).

Badge at top of README updates automatically.


Repository Structure
FraudGuardAI/
+-- .github/workflows/ci.yml          CI pipeline
+-- .pre-commit-config.yaml           Local hooks
+-- .gitignore
+-- .env.example                      Template (no secrets)
+-- docker-compose.yml
+-- README.md
+-- docs/
|   +-- model_evaluation.md           Full ML metrics
+-- backend/
|   +-- Dockerfile
|   +-- alembic/                      Migrations
|   +-- app/
|   |   +-- main.py                   FastAPI app + lifespan
|   |   +-- core/                     config.py, security.py
|   |   +-- db/                       session.py, base.py
|   |   +-- models/                   9 models
|   |   +-- schemas/                  Pydantic v2
|   |   +-- services/                 Business logic
|   |   +-- ml/                       features, inference, training
|   |   +-- api/
|   |   |   +-- deps.py               JWT + RBAC dependencies
|   |   |   +-- v1/                   auth, transactions, alerts, dashboard, reports
|   |   +-- utils/seed.py             Demo users
|   +-- tests/                        60 tests
+-- frontend/                         React + TypeScript + Vite


Database Schema
Table	Purpose
users	Auth + roles (admin/analyst/auditor)
customers	External customer reference (no PII)
transactions	Ingested events with idempotency_key UNIQUE
fraud_predictions	Every model output with model_version + feature_schema_version
fraud_rules	Configurable rule definitions
fraud_alerts	Investigation queue with status state machine
analyst_reviews	Dispositions (confirmed_fraud / legitimate / unresolved)
audit_logs	Append-only trail (all sensitive actions)
model_versions	ML registry with checksum + metrics
Development
Add a migration:

# 1. Edit a model in backend/app/models/
# 2. Generate migration
docker compose exec backend alembic revision --autogenerate -m "add new field"
# 3. Review the generated file in backend/alembic/versions/
# 4. Apply
docker compose exec backend alembic upgrade head

Retrain the live model:
docker compose exec backend python -m app.ml.train_bootstrap

Reset DB (destroys all data):

docker compose down -v
docker compose up -d
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.ml.train_bootstrap
docker compose exec backend python -m app.utils.seed


Known limitations
Synthetic live model - bootstrap model trained on synthetic data. Production would retrain on real transaction history once labeled fraud exists.

UCI research model is separate - requires V1-V28 PCA features that live transactions don't have. See docs/model_evaluation.md.

No real payment integration - prototype, not a production payment gateway.

Single-instance ML - model loaded in-memory per process. Production would use a feature server (Feast, Tecton).

No real-time streaming - HTTP ingestion. Production would use Kafka for high-throughput streams.

What this is NOT
Not a real payment processor (no money moves)

Not a regulated financial service (no compliance certifications)

Not a production bank system (no PII, no real customer data)

Not a guarantee that fraud will be detected (ML is a signal, not proof)

FraudGuard AI is a decision-support prototype demonstrating software engineering, ML, fintech domain awareness, and deployability. It is not a substitute for approved banking policies and payment infrastructure.

Tech stack
Backend:

Python 3.12

FastAPI 0.115 + Pydantic v2

SQLAlchemy 2.0 + Alembic

PostgreSQL 17

Redis 7

scikit-learn 1.5 + XGBoost 2.1

passlib + bcrypt + python-jose (JWT)

pytest + httpx + ruff

Frontend:

React 18 + TypeScript

Vite

Recharts (dashboard)

TailwindCSS (styling)

Infrastructure:

Docker + Docker Compose

GitHub Actions (CI)

pre-commit hooks

Author
Lucien Allangaye - GitHub

Built as a portfolio project demonstrating end-to-end fraud detection engineering: API design, ML pipeline, imbalanced classification, alert workflow, audit trail, and CI/CD.

License
MIT - free to use, learn from, fork.

Acknowledgments
UCI Machine Learning Repository - Credit Card Fraud dataset

Kaggle: mlg-ulb/creditcardfraud

Dal Pozzolo et al. (2015) - Learned lessons in credit card fraud detection from a practitioner perspective
'@
[System.IO.File]::WriteAllText(
p
a
t
h
,
path,content, (New-Object System.Text.UTF8Encoding 
f
a
l
s
e
)
)
W
r
i
t
e
−
H
o
s
t
"
R
E
A
D
M
E
.
m
d
c
r
e
a
t
e
d
:
false))Write−Host"README.mdcreated:((Get-Item $path).Length) bytes" -ForegroundColor Green


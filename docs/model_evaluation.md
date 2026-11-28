# Model Evaluation

FraudGuard AI uses **two models** for different purposes. Both are versioned, tracked, and evaluated honestly.

## Model 1: Live Scoring (semantic features)

**Purpose:** Score live transactions via `POST /api/v1/transactions`

**Version:** `fraud-model-bootstrap-1.0`

**Features:** 8 semantic features
- `amount` - raw transaction amount
- `hour_of_day` - derived from timestamp (0-23)
- `day_of_week` - derived from timestamp (0=Mon, 6=Sun)
- `is_weekend` - binary (dow >= 5)
- `is_night` - binary (hour < 6 or hour >= 22)
- `amount_log` - `log1p(amount)` to tame skew
- `currency_risk` - 0.1 for USD/EUR/GBP, 0.15-0.2 for others
- `type_encoded` - 0=card, 1=online, 2=transfer, 3=cash, 4=mobile, 5=unknown

**Training:** Synthetic data (20,000 rows) - placeholder pending production dataset

**Why synthetic:** Live transactions don't have PCA-transformed features. Only semantic attributes (amount, timestamp, type) are available at scoring time. A production system would retrain this model on real transaction history once sufficient labeled fraud cases exist.
## Model 2: Research Benchmark (UCI features)

**Purpose:** Demonstrate real-world imbalanced classification performance. **Not used by `/transactions`.**

**Version:** `fraud-model-uci-research-1.0`

**Dataset:** [UCI Credit Card Fraud](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud)
- 284,807 transactions
- 492 fraud (0.172% fraud rate)
- 30 columns: Time, V1-V28 (PCA-transformed), Amount, Class

**Features:** 33 total
- `V1` through `V28` - PCA components (the actual signal)
- `Amount` - raw transaction amount
- `amount_log` - `log1p(amount)`
- `hour_of_day` - from `Time` seconds
- `day_of_week` - from `Time` seconds
- `is_night` - binary flag

**Split:** 80/20 stratified, `random_state=42` for reproducibility
- Train: 227,845 rows
- Test: 56,962 rows
- Train fraud rate: 0.17%

### Why PR-AUC, not accuracy

A model predicting "never fraud" gets **99.83% accuracy** and detects **zero fraud**.

Accuracy is meaningless for imbalanced classification. PR-AUC (area under precision-recall curve) captures the precision/recall trade-off across all thresholds - the correct metric for fraud detection where fraud is rare and costly.

### Model Comparison

| Model | PR-AUC | F1@0.5 |
|---|---|---|
| LogisticRegression | **0.7237** | 0.1082 |
| RandomForest | **0.8523** | 0.8415 |
| **XGBoost (best)** | **0.8812** | 0.8586 |

These metrics match the published UCI paper benchmarks (~0.87-0.88 PR-AUC for XGBoost on this dataset).

### Threshold tuning

We choose the decision threshold that minimizes **operational cost**:

- Cost of a **false positive** (analyst reviews a legitimate transaction): **1.0**
- Cost of a **missed fraud** (customer loss + regulatory exposure): **10.0**

Chosen threshold: **0.0029** - dramatically lower than the default 0.5, because the model is willing to accept many false positives to catch nearly all fraud.

### Confusion matrix at chosen threshold

|  | Predicted legit | Predicted fraud |
|---|---|---|
| **Actual legit** | 56,378 (TN) | 486 (FP) |
| **Actual fraud** | 9 (FN) | 89 (TP) |

**Interpretation:**

- **Recall 90.8%** - catches 89 of 98 fraud cases in test set
- **Precision 15.5%** - 6 of every 7 alerts are false positives
- **Total cost: 576** (486 FP x 1.0 + 9 FN x 10.0)
- **Alternative:** at threshold 0.5, precision ~0.86, recall ~0.85 - better precision, miss more fraud

**The threshold is a business decision, not a model decision.** If analyst capacity is the constraint, raise the threshold. If missed fraud is the constraint, lower it.

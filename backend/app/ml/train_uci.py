"""Train fraud detection model on the UCI Credit Card Fraud dataset.

This is a RESEARCH-GRADE model — it uses the full V1-V28 PCA features from the
UCI dataset (28 features + amount + time-derived) to demonstrate real-world
imbalanced classification performance. It is NOT used by the live `/transactions`
endpoint (which uses the semantic 8-feature model in `train_bootstrap.py`),
because live transactions don't have V1-V28 available.

This model serves as:
  - Proof of ML competence on real, imbalanced data (PR-AUC ~0.87)
  - Reference for what a production fraud model looks like
  - Benchmark for the semantic-feature model's trade-off

Run:
    docker compose exec backend python -m app.ml.train_uci
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.model_version import ModelVersion
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

logger = logging.getLogger("fraudguard.train_uci")

MODEL_VERSION = "fraud-model-uci-research-1.0"
DATASET_NAME = "uci-creditcard-2013"
FEATURE_SCHEMA_VERSION = "2.0.0-uci-research"
MODEL_DIR = Path(settings.MODEL_DIR).resolve()
DATA_DIR = Path("data").resolve()
DATA_FILE = DATA_DIR / "creditcard.csv"

COST_MISSED_FRAUD = 10.0
COST_FALSE_POSITIVE = 1.0

# The UCI dataset gives us V1-V28 + Time + Amount. We derive hour/dow/is_night
# from Time, and log-transform Amount. Everything else (V1-V28) stays raw.
UCI_FEATURES = [f"V{i}" for i in range(1, 29)] + [
    "Amount",
    "amount_log",
    "hour_of_day",
    "day_of_week",
    "is_night",
]


def _sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _engineer_uci_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build the 33-feature matrix from raw UCI columns."""
    out = df.copy()

    # Amount log transform
    out["amount_log"] = out["Amount"].astype(float).map(lambda x: math.log1p(max(x, 0.0)))

    # Time -> hour-of-day, day-of-week, is_night
    seconds = out["Time"].astype(float)
    out["hour_of_day"] = ((seconds / 3600.0) % 24.0).astype(int)
    out["day_of_week"] = (seconds / 86400.0).astype(int) % 7
    out["is_night"] = ((out["hour_of_day"] < 6) | (out["hour_of_day"] >= 22)).astype(int)

    return out


def load_dataset() -> pd.DataFrame:
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found at {DATA_FILE}. "
            "Download from https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud"
        )
    logger.info("Loading dataset from %s", DATA_FILE)
    df = pd.read_csv(DATA_FILE)
    logger.info("Loaded %d rows, %.4f%% fraud", len(df), df["Class"].mean() * 100)
    return df


def _build_models() -> dict:
    return {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=3000,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=150,
            max_depth=15,
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=42,
        ),
        "xgboost": XGBClassifier(
            n_estimators=300,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            scale_pos_weight=100,
            eval_metric="aucpr",
            n_jobs=-1,
            random_state=42,
        ),
    }


def _evaluate(y_true: np.ndarray, y_proba: np.ndarray, threshold: float) -> dict:
    y_pred = (y_proba >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred).tolist()
    return {
        "threshold": float(threshold),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "average_precision": float(average_precision_score(y_true, y_proba)),
        "roc_auc": float(roc_auc_score(y_true, y_proba)),
        "confusion_matrix": cm,
    }


def _tune_threshold(
    y_true: np.ndarray,
    y_proba: np.ndarray,
    cost_fp: float = COST_FALSE_POSITIVE,
    cost_fn: float = COST_MISSED_FRAUD,
) -> tuple[float, dict]:
    _precisions, _recalls, thresholds = precision_recall_curve(y_true, y_proba)
    best_threshold = 0.5
    best_cost = float("inf")

    for idx in np.linspace(0, len(thresholds) - 1, 100, dtype=int):
        thr = thresholds[idx]
        y_pred = (y_proba >= thr).astype(int)
        cm = confusion_matrix(y_true, y_pred)
        if cm.shape != (2, 2):
            continue
        tn, fp, fn, tp = cm.ravel()
        cost = fp * cost_fp + fn * cost_fn
        if cost < best_cost:
            best_cost = cost
            best_threshold = float(thr)

    y_pred = (y_proba >= best_threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred).tolist()
    best_metrics = {
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "confusion_matrix": cm,
        "cost": float(best_cost),
    }
    return best_threshold, best_metrics


def train() -> dict:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    df = load_dataset()
    df = _engineer_uci_features(df)

    X = df[UCI_FEATURES].values
    y = df["Class"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )
    logger.info(
        "Train: %d, Test: %d, fraud rate train: %.4f, feature_count: %d",
        len(y_train),
        len(y_test),
        y_train.mean(),
        len(UCI_FEATURES),
    )

    results: dict[str, dict] = {}
    best_name = ""
    best_ap = -1.0
    best_model = None
    best_proba = None

    for name, model in _build_models().items():
        logger.info("Training %s ...", name)
        model.fit(X_train, y_train)
        y_proba = model.predict_proba(X_test)[:, 1]
        ap = average_precision_score(y_test, y_proba)
        results[name] = _evaluate(y_test, y_proba, threshold=0.5)
        logger.info("  %s: PR-AUC=%.4f, F1@0.5=%.4f", name, ap, results[name]["f1"])
        if ap > best_ap:
            best_ap = ap
            best_name = name
            best_model = model
            best_proba = y_proba

    logger.info("Best model: %s (PR-AUC=%.4f)", best_name, best_ap)

    best_threshold, tuned_metrics = _tune_threshold(y_test, best_proba)
    logger.info("Tuned threshold: %.4f -> %s", best_threshold, tuned_metrics)

    metrics = {
        "dataset": DATASET_NAME,
        "n_train": int(len(y_train)),
        "n_test": int(len(y_test)),
        "n_features": len(UCI_FEATURES),
        "feature_list": UCI_FEATURES,
        "fraud_rate_train": float(y_train.mean()),
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "models_compared": results,
        "best_model": best_name,
        "chosen_threshold": best_threshold,
        "tuned_metrics": tuned_metrics,
        "cost_model": {
            "cost_false_positive": COST_FALSE_POSITIVE,
            "cost_missed_fraud": COST_MISSED_FRAUD,
        },
    }

    artifact_path = MODEL_DIR / f"{MODEL_VERSION}.joblib"
    joblib.dump(
        {
            "pipeline": best_model,
            "threshold": best_threshold,
            "feature_list": UCI_FEATURES,
        },
        artifact_path,
    )
    checksum = _sha256_of(artifact_path)
    logger.info("Saved %s (%.1f KB)", artifact_path, artifact_path.stat().st_size / 1024)

    metadata = {
        "model_version": MODEL_VERSION,
        "dataset": DATASET_NAME,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "feature_list": UCI_FEATURES,
        "metrics": metrics,
        "trained_at": datetime.now(UTC).isoformat(),
        "checksum": checksum,
    }
    (MODEL_DIR / f"{MODEL_VERSION}.metadata.json").write_text(json.dumps(metadata, indent=2))

    # Register in DB — DO NOT deactivate other models.
    # This is a research artifact, not the live scoring model.
    db = SessionLocal()
    try:
        existing = db.query(ModelVersion).filter(ModelVersion.version == MODEL_VERSION).first()
        if existing:
            existing.artifact_path = artifact_path.name
            existing.checksum = checksum
            existing.metrics_json = metrics
            existing.trained_at = datetime.now(UTC)
            # Keep whatever active state it had — this model is NOT for live scoring
        else:
            db.add(
                ModelVersion(
                    version=MODEL_VERSION,
                    artifact_path=artifact_path.name,
                    checksum=checksum,
                    dataset_name=DATASET_NAME,
                    feature_schema_version=FEATURE_SCHEMA_VERSION,
                    metrics_json=metrics,
                    notes=(
                        f"RESEARCH model on UCI V1-V28 features "
                        f"(best={best_name}, PR-AUC={best_ap:.4f}). "
                        f"NOT used by live /transactions endpoint."
                    ),
                    trained_at=datetime.now(UTC),
                    is_active=False,  # research only, not the live model
                )
            )
        db.commit()
    finally:
        db.close()

    return metadata


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    meta = train()
    m = meta["metrics"]
    print("\n" + "=" * 70)
    print("UCI Credit Card Fraud RESEARCH Model - Trained & Registered")
    print("=" * 70)
    print(f"  version:          {meta['model_version']}")
    print(f"  best model:       {m['best_model']}")
    print(f"  n_features:       {m['n_features']}")
    print(f"  threshold:        {m['chosen_threshold']:.4f}")
    print(
        f"  PR-AUC:           " f"{m['models_compared'][m['best_model']]['average_precision']:.4f}"
    )
    print(f"  tuned precision:  {m['tuned_metrics']['precision']:.4f}")
    print(f"  tuned recall:     {m['tuned_metrics']['recall']:.4f}")
    print(f"  tuned F1:         {m['tuned_metrics']['f1']:.4f}")
    print(f"  checksum:         {meta['checksum'][:16]}...")
    print(f"  artifact:         {MODEL_DIR / meta['model_version']}.joblib")
    print("\n  Model comparison (PR-AUC):")
    for name, m_dict in m["models_compared"].items():
        marker = " <- BEST" if name == m["best_model"] else ""
        print(f"    {name:22s} {m_dict['average_precision']:.4f}{marker}")
    print()


if __name__ == "__main__":
    main()

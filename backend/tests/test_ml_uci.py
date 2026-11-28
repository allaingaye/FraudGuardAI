"""Unit tests for UCI feature engineering. Does NOT load the full dataset."""

import numpy as np
import pandas as pd
from app.ml.feature_engineering import engineer_features, uci_to_live_features
from app.ml.features import FEATURE_COLUMNS


def _fake_uci_df(n: int = 100) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "Time": rng.uniform(0, 172800, n),
            "V1": rng.normal(0, 1, n),
            "V2": rng.normal(0, 1, n),
            "V3": rng.normal(0, 1, n),
            "Amount": rng.uniform(1, 1000, n),
            "Class": rng.integers(0, 2, n),
        }
    )


def test_engineer_features_produces_all_columns():
    df = _fake_uci_df()
    result = engineer_features(df)
    for col in FEATURE_COLUMNS:
        assert col in result.columns, f"missing {col}"
    assert "Class" in result.columns
    assert len(result) == len(df)


def test_hour_of_day_in_range():
    df = _fake_uci_df(200)
    result = engineer_features(df)
    assert result["hour_of_day"].min() >= 0
    assert result["hour_of_day"].max() < 24


def test_day_of_week_in_range():
    df = _fake_uci_df(200)
    result = engineer_features(df)
    assert result["day_of_week"].min() >= 0
    assert result["day_of_week"].max() <= 6


def test_amount_log_non_negative():
    df = _fake_uci_df()
    result = engineer_features(df)
    assert (result["amount_log"] >= 0).all()


def test_is_weekend_and_is_night_binary():
    df = _fake_uci_df()
    result = engineer_features(df)
    for col in ["is_weekend", "is_night"]:
        assert set(result[col].unique()).issubset({0, 1})


def test_type_encoded_in_range():
    df = _fake_uci_df()
    result = engineer_features(df)
    assert result["type_encoded"].dtype in (np.int64, np.int32)
    assert result["type_encoded"].min() >= 0
    assert result["type_encoded"].max() <= 5


def test_uci_to_live_features_shape():
    f = uci_to_live_features(amount=100.0, hour=14, dow=3, tx_type="card_payment")
    for col in FEATURE_COLUMNS:
        assert col in f
    assert f["amount"] == 100.0
    assert f["is_weekend"] == 0
    assert f["is_night"] == 0
    assert f["type_encoded"] == 0

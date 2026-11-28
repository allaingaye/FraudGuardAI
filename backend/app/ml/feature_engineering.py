"""UCI Credit Card Fraud dataset feature engineering.

Maps raw CSV columns (Time, V1-V28, Amount, Class) to the SAME 8 features
used by `app.ml.features.FEATURE_COLUMNS`, so the trained model can score
live transactions through the existing pipeline.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from app.ml.features import CURRENCY_RISK, FEATURE_COLUMNS, TYPE_ENCODING


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Transform raw UCI dataframe -> DataFrame with FEATURE_COLUMNS + Class."""
    out = pd.DataFrame(index=df.index)

    out["amount"] = df["Amount"].astype(float)

    seconds = df["Time"].astype(float)
    hour_float = (seconds / 3600.0) % 24.0
    out["hour_of_day"] = hour_float.astype(int)

    day_index = (seconds / 86400.0).astype(int) % 7
    out["day_of_week"] = day_index.astype(int)

    out["is_weekend"] = (out["day_of_week"] >= 5).astype(int)
    out["is_night"] = ((out["hour_of_day"] < 6) | (out["hour_of_day"] >= 22)).astype(int)

    out["amount_log"] = df["Amount"].astype(float).map(lambda x: math.log1p(max(x, 0.0)))

    out["currency_risk"] = CURRENCY_RISK["USD"]

    v1 = df["V1"].astype(float)
    type_bins = (
        pd.cut(
            v1,
            bins=[-np.inf, -2.0, -0.5, 0.5, 2.0, np.inf],
            labels=[0, 1, 2, 3, 4],
        )
        .astype("Int64")
        .fillna(5)
        .astype(int)
    )
    out["type_encoded"] = type_bins

    out = out[list(FEATURE_COLUMNS)]

    if "Class" in df.columns:
        out["Class"] = df["Class"].astype(int)

    return out


def uci_to_live_features(amount: float, hour: int, dow: int, tx_type: str) -> dict:
    """Reverse direction: real-world transaction -> UCI-space feature dict."""
    return {
        "amount": amount,
        "hour_of_day": hour,
        "day_of_week": dow,
        "is_weekend": 1 if dow >= 5 else 0,
        "is_night": 1 if (hour < 6 or hour >= 22) else 0,
        "amount_log": math.log1p(max(amount, 0.0)),
        "currency_risk": CURRENCY_RISK["USD"],
        "type_encoded": TYPE_ENCODING.get(tx_type.lower(), 5),
    }

# apps/api/tests/modules/forecasting/test_features.py
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from app.modules.forecasting.engine.features import (
    ENGINEERED_FEATURE_COLUMNS,
    build_features,
    feature_columns_for_frame,
)


def _series(n_days: int = 60, start: date = date(2026, 1, 1)) -> pd.DataFrame:
    rows = []
    for i in range(n_days):
        rows.append({"date": start + timedelta(days=i), "units_sold": float(10 + (i % 7))})
    return pd.DataFrame(rows)


def test_lag_features_strictly_look_back():
    df = _series(60)
    feats = build_features(df, target_col="units_sold")
    # For every row, lag_1 must equal units_sold[i-1] (NaN at i=0).
    for i in range(1, len(feats)):
        assert feats.loc[i, "lag_1"] == feats.loc[i - 1, "units_sold"]
    assert np.isnan(feats.loc[0, "lag_1"])


def test_lag_7_and_28_look_back():
    df = _series(60)
    feats = build_features(df, target_col="units_sold")
    for i in range(7, len(feats)):
        assert feats.loc[i, "lag_7"] == feats.loc[i - 7, "units_sold"]
    for i in range(28, len(feats)):
        assert feats.loc[i, "lag_28"] == feats.loc[i - 28, "units_sold"]


def test_roll_mean_ends_one_day_before_target():
    df = _series(60)
    feats = build_features(df, target_col="units_sold")
    # roll_mean_7 at index 10 = mean of units_sold[3..9] (window ends at i-1 = 9).
    expected = df.loc[3:9, "units_sold"].mean()
    assert feats.loc[10, "roll_mean_7"] == pytest.approx(expected)


def test_calendar_features_present():
    df = _series(60)
    feats = build_features(df, target_col="units_sold")
    for col in ("dow", "dow_sin", "dow_cos", "month", "month_sin", "month_cos",
                "dayofyear", "is_month_start", "is_month_end"):
        assert col in feats.columns


def test_feature_columns_for_frame_includes_present_covariates():
    df = _series(30)
    df["temp_high_c"] = 20.0
    df["promotion_active"] = 0.0
    feats = build_features(df, target_col="units_sold")
    cols = feature_columns_for_frame(feats)
    assert "temp_high_c" in cols
    assert "promotion_active" in cols
    assert "discount_pct" not in cols  # not present in frame
    for c in ENGINEERED_FEATURE_COLUMNS:
        assert c in cols

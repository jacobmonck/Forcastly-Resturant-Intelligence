"""
Feature engineering for the LightGBM forecasting engine.

The features here are designed to be safe to compute on a combined
(history + future) frame where future rows have NaN targets — every
lag/rolling feature uses .shift() so it only reads strictly past values.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Engineered features always present regardless of covariate availability.
ENGINEERED_FEATURE_COLUMNS: list[str] = [
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_28",
    "roll_mean_7",
    "roll_mean_28",
    "roll_std_7",
    "dow",
    "dow_sin",
    "dow_cos",
    "month",
    "month_sin",
    "month_cos",
    "dayofyear",
    "is_month_start",
    "is_month_end",
]

# Covariate columns we'll forward to the model when they're in the frame.
COVARIATE_FEATURE_COLUMNS: list[str] = [
    "temp_high_c",
    "temp_low_c",
    "precipitation_mm",
    "snowfall_mm",
    "is_weekend",
    "is_holiday",
    "promotion_active",
    "discount_pct",
]


def build_features(df: pd.DataFrame, target_col: str = "units_sold") -> pd.DataFrame:
    """
    Add engineered features to a single-series DataFrame.

    Expects columns: date, units_sold (NaN allowed for future rows), and any
    covariate columns present. Rows must already be sorted by date.
    """
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"])
    out = out.sort_values("date").reset_index(drop=True)

    # Lags — strictly look back, never at the current target.
    out["lag_1"] = out[target_col].shift(1)
    out["lag_7"] = out[target_col].shift(7)
    out["lag_14"] = out[target_col].shift(14)
    out["lag_28"] = out[target_col].shift(28)

    # Rolling stats — shift(1) so the window ends one day before the target.
    shifted = out[target_col].shift(1)
    out["roll_mean_7"] = shifted.rolling(7, min_periods=1).mean()
    out["roll_mean_28"] = shifted.rolling(28, min_periods=1).mean()
    out["roll_std_7"] = shifted.rolling(7, min_periods=2).std()

    # Calendar features.
    dow = out["date"].dt.dayofweek
    month = out["date"].dt.month
    out["dow"] = dow
    out["dow_sin"] = np.sin(2 * np.pi * dow / 7)
    out["dow_cos"] = np.cos(2 * np.pi * dow / 7)
    out["month"] = month
    out["month_sin"] = np.sin(2 * np.pi * month / 12)
    out["month_cos"] = np.cos(2 * np.pi * month / 12)
    out["dayofyear"] = out["date"].dt.dayofyear
    out["is_month_start"] = out["date"].dt.is_month_start.astype(int)
    out["is_month_end"] = out["date"].dt.is_month_end.astype(int)

    return out


def feature_columns_for_frame(df: pd.DataFrame) -> list[str]:
    """The full feature list = engineered + any present covariates."""
    present_covariates = [c for c in COVARIATE_FEATURE_COLUMNS if c in df.columns]
    return ENGINEERED_FEATURE_COLUMNS + present_covariates

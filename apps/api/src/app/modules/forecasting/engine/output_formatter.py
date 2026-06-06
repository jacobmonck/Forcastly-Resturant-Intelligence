from __future__ import annotations

import uuid

import pandas as pd

from app.exceptions import ForecastError

# Supported quantile column naming conventions from Chronos and other libraries
QUANTILE_COLUMN_ALIASES = {
    "predicted_units_low": ["0.1", "q0.1", "p10", "quantile_0.1"],
    "predicted_units_expected": ["0.5", "q0.5", "p50", "quantile_0.5"],
    "predicted_units_high": ["0.9", "q0.9", "p90", "quantile_0.9"],
}


def _find_quantile_col(df: pd.DataFrame, aliases: list[str]) -> str | None:
    for alias in aliases:
        if alias in df.columns:
            return alias
    return None


def normalize_forecast_output(
    raw_df: pd.DataFrame,
    business_id: uuid.UUID,
    forecast_job_id: uuid.UUID,
    model_id: str,
) -> pd.DataFrame:
    """
    Normalize raw forecast output into canonical columns.

    Handles multiple quantile naming conventions. Parses series_id back into
    business_id / location_id / item_id. Clamps negatives to zero.
    """
    if raw_df.empty:
        return pd.DataFrame(
            columns=[
                "id",
                "forecast_job_id",
                "business_id",
                "location_id",
                "item_id",
                "date",
                "predicted_units_low",
                "predicted_units_expected",
                "predicted_units_high",
                "model_id",
            ]
        )

    col_map: dict[str, str] = {}
    for canonical, aliases in QUANTILE_COLUMN_ALIASES.items():
        found = _find_quantile_col(raw_df, aliases)
        if found is None:
            raise ForecastError(
                f"Missing quantile column for '{canonical}'. "
                f"Available columns: {list(raw_df.columns)}"
            )
        col_map[found] = canonical

    result = raw_df.rename(columns=col_map).copy()

    for col in ["predicted_units_low", "predicted_units_expected", "predicted_units_high"]:
        result[col] = result[col].clip(lower=0).round(0).astype(float)

    series_parts = result["series_id"].str.split("__", expand=True)
    if series_parts.shape[1] < 3:
        raise ForecastError("series_id must have format '{business_id}__{location_id}__{item_id}'")

    result["business_id"] = str(business_id)
    result["location_id"] = series_parts[1]
    result["item_id"] = series_parts[2]
    result["forecast_job_id"] = str(forecast_job_id)
    result["model_id"] = model_id
    result["id"] = [str(uuid.uuid4()) for _ in range(len(result))]

    keep = [
        "id",
        "forecast_job_id",
        "business_id",
        "location_id",
        "item_id",
        "date",
        "predicted_units_low",
        "predicted_units_expected",
        "predicted_units_high",
        "model_id",
    ]
    return result[keep]

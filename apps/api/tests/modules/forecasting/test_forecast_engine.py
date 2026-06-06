from __future__ import annotations

import uuid
from datetime import date, timedelta

import pandas as pd
import pytest

from app.modules.forecasting.engine.metrics import compute_all_metrics
from app.modules.forecasting.engine.mock_engine import MockForecastEngine
from app.modules.forecasting.engine.output_formatter import normalize_forecast_output


def make_context_df(series_id: str, n_days: int = 60) -> pd.DataFrame:
    rows = []
    base = date(2026, 1, 1)
    for i in range(n_days):
        rows.append(
            {
                "series_id": series_id,
                "date": base + timedelta(days=i),
                "units_sold": float(10 + (i % 7)),
                "temp_high_c": 20.0,
                "temp_low_c": 10.0,
                "precipitation_mm": 0.0,
                "snowfall_mm": 0.0,
                "is_weekend": 1.0 if (base + timedelta(days=i)).weekday() >= 5 else 0.0,
                "is_holiday": 0.0,
                "promotion_active": 0.0,
                "discount_pct": 0.0,
            }
        )
    return pd.DataFrame(rows)


def make_future_df(series_id: str, start: date, horizon: int = 7) -> pd.DataFrame:
    rows = []
    for i in range(horizon):
        d = start + timedelta(days=i)
        rows.append(
            {
                "series_id": series_id,
                "date": d,
                "temp_high_c": 22.0,
                "temp_low_c": 12.0,
                "precipitation_mm": 0.0,
                "snowfall_mm": 0.0,
                "is_weekend": 1.0 if d.weekday() >= 5 else 0.0,
                "is_holiday": 0.0,
                "promotion_active": 0.0,
                "discount_pct": 0.0,
            }
        )
    return pd.DataFrame(rows)


def test_mock_engine_predict():
    engine = MockForecastEngine()
    business_id = uuid.uuid4()
    location_id = uuid.uuid4()
    item_id = uuid.uuid4()
    series_id = f"{business_id}__{location_id}__{item_id}"

    ctx = make_context_df(series_id)
    fut = make_future_df(series_id, date(2026, 3, 2))

    result = engine.predict(ctx, fut, prediction_length=7)
    assert not result.empty
    assert "0.1" in result.columns or "q0.1" in result.columns or "p10" in result.columns


def test_output_formatter_normalizes():
    business_id = uuid.uuid4()
    location_id = uuid.uuid4()
    item_id = uuid.uuid4()
    job_id = uuid.uuid4()
    series_id = f"{business_id}__{location_id}__{item_id}"

    raw = pd.DataFrame(
        [
            {
                "series_id": series_id,
                "date": date(2026, 3, 2),
                "0.1": 5.0,
                "0.5": 10.0,
                "0.9": 15.0,
            },
            {
                "series_id": series_id,
                "date": date(2026, 3, 3),
                "0.1": -1.0,
                "0.5": 8.0,
                "0.9": 12.0,
            },
        ]
    )

    normalized = normalize_forecast_output(raw, business_id, job_id, "test-model")
    assert len(normalized) == 2
    assert "predicted_units_low" in normalized.columns
    assert "predicted_units_expected" in normalized.columns
    assert "predicted_units_high" in normalized.columns
    assert normalized["predicted_units_low"].min() >= 0


def test_output_formatter_missing_quantile():
    from app.exceptions import ForecastError

    raw = pd.DataFrame([{"series_id": "a__b__c", "date": date(2026, 1, 1), "only_col": 1.0}])
    with pytest.raises(ForecastError):
        normalize_forecast_output(raw, uuid.uuid4(), uuid.uuid4(), "test")


def test_metrics_computation():
    actual = [10.0, 20.0, 15.0, 30.0]
    predicted = [12.0, 18.0, 14.0, 28.0]
    metrics = compute_all_metrics(actual, predicted)
    assert "mae" in metrics
    assert "rmse" in metrics
    assert "wape" in metrics
    assert "bias_direction" in metrics
    assert metrics["mae"] >= 0
    assert metrics["rmse"] >= 0


def test_metrics_zero_actual_wape():
    actual = [0.0, 0.0, 0.0]
    predicted = [1.0, 2.0, 3.0]
    metrics = compute_all_metrics(actual, predicted)
    assert metrics["wape"] is None


def test_mock_engine_model_id():
    assert MockForecastEngine().model_id == "mock-engine-v1"

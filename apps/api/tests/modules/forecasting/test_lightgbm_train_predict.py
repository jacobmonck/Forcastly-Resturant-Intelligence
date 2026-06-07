from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from app.exceptions import ForecastError
from app.modules.forecasting.engine.lightgbm_engine import LightGBMEngine


@pytest.fixture(autouse=True)
def _hmac_secret(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-lgbm-tests")
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _make_level_shift_data(n_series: int = 5, n_days: int = 90) -> pd.DataFrame:
    """Same pattern that bundle_roundtrip uses: sharp level shift naive misses
    but LightGBM catches via lag_1/lag_7. Beats baseline-reject guard.
    """
    rng = np.random.default_rng(0)
    rows = []
    base = date(2026, 1, 1)
    shift_day = n_days - 30
    for s in range(n_series):
        sid = f"biz__loc__item{s}"
        level = 10 + s * 2
        for i in range(n_days):
            d = base + timedelta(days=i)
            dow = d.weekday()
            dow_effect = [1.0, 1.1, 1.0, 1.2, 1.5, 2.0, 1.8][dow]
            shift_mult = 2.0 if i >= shift_day else 1.0
            noise = rng.normal(scale=0.3)
            units = max(0.0, level * dow_effect * shift_mult + noise)
            rows.append({"series_id": sid, "date": d, "units_sold": units})
    return pd.DataFrame(rows)


def _split_ctx_fut(df: pd.DataFrame, horizon: int = 14):
    cutoff = df["date"].max() - pd.Timedelta(days=horizon)
    ctx = df[df["date"] <= cutoff].copy()
    fut_actuals = df[df["date"] > cutoff].copy()
    fut = fut_actuals.drop(columns=["units_sold"]).copy()
    return ctx, fut, fut_actuals


def test_train_predict_beats_threshold_wape():
    data = _make_level_shift_data()
    ctx, fut, actuals = _split_ctx_fut(data, horizon=14)
    engine = LightGBMEngine()
    bundle = engine.train(ctx)
    engine.load_trained_model(bundle)
    preds = engine.predict(ctx, fut, prediction_length=14)
    actuals = actuals.copy()
    actuals["date"] = pd.to_datetime(actuals["date"])
    merged = actuals.merge(preds, on=["series_id", "date"], how="inner")
    from app.modules.forecasting.engine.metrics import compute_wape

    wape = compute_wape(merged["units_sold"].tolist(), merged["0.5"].tolist())
    assert wape is not None
    assert wape < 0.35


def test_quantile_monotonicity():
    data = _make_level_shift_data()
    ctx, fut, _ = _split_ctx_fut(data, horizon=14)
    engine = LightGBMEngine()
    bundle = engine.train(ctx)
    engine.load_trained_model(bundle)
    preds = engine.predict(ctx, fut, prediction_length=14)
    for _, row in preds.iterrows():
        assert row["0.1"] <= row["0.5"] + 1e-6
        assert row["0.5"] <= row["0.9"] + 1e-6


def test_unknown_series_falls_back_to_naive():
    data = _make_level_shift_data(n_series=3)
    ctx, fut, _ = _split_ctx_fut(data, horizon=14)
    engine = LightGBMEngine()
    engine.load_trained_model(engine.train(ctx))

    new_sid = "biz__loc__item_NEW"
    add_ctx = pd.DataFrame([
        {"series_id": new_sid, "date": d.date(), "units_sold": 5.0 + (d.weekday())}
        for d in pd.date_range(start=date(2026, 1, 1), periods=60, freq="D")
    ])
    add_fut = pd.DataFrame([
        {"series_id": new_sid, "date": d.date()}
        for d in pd.date_range(start=ctx["date"].max() + pd.Timedelta(days=1), periods=14, freq="D")
    ])
    ctx_all = pd.concat([ctx, add_ctx], ignore_index=True)
    fut_all = pd.concat([fut, add_fut], ignore_index=True)

    preds = engine.predict(ctx_all, fut_all, prediction_length=14)
    assert (preds["series_id"] == new_sid).sum() == 14


def test_insufficient_data_raises():
    short = pd.DataFrame([
        {"series_id": "biz__loc__item0", "date": date(2026, 1, 1) + timedelta(days=i), "units_sold": 1.0}
        for i in range(10)
    ])
    engine = LightGBMEngine()
    with pytest.raises(ForecastError):
        engine.train(short)

from __future__ import annotations

from datetime import date, timedelta
import uuid

import numpy as np
import pandas as pd
import pytest

from app.modules.forecasting.model_training import train_business_model


@pytest.fixture(autouse=True)
def _hmac_secret(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-for-model-training-tests")
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _level_shift_business(biz_id: uuid.UUID, n_days: int = 90, n_items: int = 4) -> pd.DataFrame:
    """Sharp level-shift fixture that LightGBM beats naive on (same shape as
    test_bundle_roundtrip._synthetic_ctx)."""
    rng = np.random.default_rng(0)
    rows = []
    base = date(2026, 1, 1)
    loc = uuid.uuid4()
    shift_day = n_days - 30
    for s in range(n_items):
        item = uuid.uuid4()
        sid = f"{biz_id}__{loc}__{item}"
        for i in range(n_days):
            d = base + timedelta(days=i)
            dow_effect = [1.0, 1.1, 1.0, 1.2, 1.5, 2.0, 1.8][d.weekday()]
            shift_mult = 2.0 if i >= shift_day else 1.0
            units = max(0.0, (10 + s) * dow_effect * shift_mult + rng.normal(scale=0.3))
            rows.append({"series_id": sid, "date": d, "units_sold": units})
    return pd.DataFrame(rows)


def test_train_business_model_persists_v2_bundle(db, business_id, monkeypatch):
    ctx = _level_shift_business(business_id)
    monkeypatch.setattr(
        "app.modules.forecasting.model_training._load_business_history",
        lambda *a, **kw: ctx,
    )
    written: dict = {}
    monkeypatch.setattr(
        "app.modules.forecasting.model_training._persist_bundle_to_storage",
        lambda key, blob: written.setdefault("blob", blob) or "s3://bucket/" + key,
    )

    record = train_business_model(business_id, db)
    assert record is not None
    assert record.bundle_schema_version == 2
    assert record.is_active is True
    assert record.baseline_wape is not None
    assert "blob" in written


def test_train_business_model_rejects_when_not_better_than_baseline(db, business_id, monkeypatch):
    """Engine raises ForecastError with 'not measurably better'; train_business_model propagates it."""
    rng = np.random.default_rng(0)
    rows = []
    base = date(2026, 1, 1)
    loc = uuid.uuid4()
    item = uuid.uuid4()
    sid = f"{business_id}__{loc}__{item}"
    for i in range(90):
        rows.append({
            "series_id": sid,
            "date": base + timedelta(days=i),
            "units_sold": float(rng.uniform(5, 15)),
        })
    ctx = pd.DataFrame(rows)
    monkeypatch.setattr(
        "app.modules.forecasting.model_training._load_business_history",
        lambda *a, **kw: ctx,
    )
    # Simulate the engine baseline-reject guard firing regardless of the data.
    from app.exceptions import ForecastError as _FE

    def _reject_train(self, *a, **kw):
        raise _FE(
            "LightGBM val WAPE 0.9500 is not measurably better than "
            "seasonal-naive baseline 0.9500 (margin 0.95); refusing to ship bundle."
        )

    monkeypatch.setattr(
        "app.modules.forecasting.engine.lightgbm_engine.LightGBMEngine.train",
        _reject_train,
    )

    with pytest.raises(Exception, match="not measurably better"):
        train_business_model(business_id, db)

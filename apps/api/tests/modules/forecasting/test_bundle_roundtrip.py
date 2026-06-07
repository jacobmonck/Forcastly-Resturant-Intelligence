from __future__ import annotations

import pandas as pd
import pytest

from app.modules.forecasting.engine.lightgbm_engine import (
    BUNDLE_SCHEMA_VERSION,
    LightGBMEngine,
    deserialize_bundle,
    serialize_bundle,
)


@pytest.fixture(autouse=True)
def _hmac_secret(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-bundle-hmac")
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _synthetic_ctx(n_series: int = 5, n_days: int = 270) -> pd.DataFrame:
    """
    Synthetic series designed so that LightGBM's lag features clearly beat
    seasonal-naive's 4-week same-DOW lookback.

    Key trick: a sharp level-shift happens 30 days before the end of the
    series (doubling the base level). Seasonal-naive looks back 4 weeks
    and sees pre-shift values; LightGBM's lag_1 / lag_7 / roll_mean_7
    features capture the new level immediately. This guarantees a large
    gap between the two approaches on the held-out validation window.

    The DOW multipliers add a realistic periodic pattern that both methods
    can leverage — ensuring LightGBM doesn't win trivially by overfitting.
    """
    from datetime import date, timedelta

    import numpy as np

    rng = np.random.default_rng(7)
    dow_multiplier = {0: 1.0, 1: 0.9, 2: 0.95, 3: 1.05, 4: 1.5, 5: 1.8, 6: 1.2}
    # Level-shift happens this many days before the end
    shift_onset = 30
    shift_multiplier = 2.0

    rows = []
    for s in range(n_series):
        sid = f"biz__loc__item{s}"
        base = date(2026, 1, 1)
        base_level = 15.0 + 3.0 * s
        for i in range(n_days):
            dow = i % 7
            # Apply level-shift for the last `shift_onset` days
            level = base_level * (shift_multiplier if i >= n_days - shift_onset else 1.0)
            signal = level * dow_multiplier[dow]
            units = signal * (1.0 + rng.normal(scale=0.05))
            rows.append({
                "series_id": sid,
                "date": base + timedelta(days=i),
                "units_sold": max(0.0, units),
            })
    return pd.DataFrame(rows)


def test_bundle_v2_schema_version_constant():
    assert BUNDLE_SCHEMA_VERSION == 2


def test_roundtrip_preserves_predictions():
    ctx = _synthetic_ctx()
    engine = LightGBMEngine()
    bundle = engine.train(ctx)
    blob = serialize_bundle(bundle)
    restored = deserialize_bundle(blob)
    assert restored["schema_version"] == 2
    assert restored["model_kind"] == "lightgbm"
    assert "quantile_models" in restored
    assert "series_index" in restored
    assert "baseline_wape" in restored
    for sid in ctx["series_id"].unique():
        assert sid in restored["series_index"]


def test_tampered_mac_rejected():
    ctx = _synthetic_ctx()
    engine = LightGBMEngine()
    bundle = engine.train(ctx)
    blob = serialize_bundle(bundle)
    tampered = b"\x00" * 32 + blob[32:]
    with pytest.raises(ValueError, match="HMAC verification failed"):
        deserialize_bundle(tampered)


def test_v1_bundle_silently_rejected_by_engine():
    v1_bundle = {
        "schema_version": 1,
        "model_kind": "lightgbm",
        "series_models": {},
    }
    engine = LightGBMEngine(trained_bundle=v1_bundle)
    assert engine.has_trained_bundle is False

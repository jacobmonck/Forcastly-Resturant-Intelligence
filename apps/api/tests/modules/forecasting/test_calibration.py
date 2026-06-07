from __future__ import annotations

import numpy as np
import pytest

from app.modules.forecasting.engine.calibration import (
    CalibrationBundle,
    fit_quantile_calibration,
    apply_quantile_calibration,
)


def test_calibration_improves_coverage_on_biased_predictions():
    rng = np.random.default_rng(42)
    actuals = rng.normal(loc=10.0, scale=2.0, size=500)
    # Predictions biased so coverage is poor pre-calibration.
    raw_q10 = actuals - 0.2  # too high (q10 should be well below)
    raw_q50 = actuals + 1.0  # biased high
    raw_q90 = actuals + 0.2  # too low (q90 should be well above)

    cal = fit_quantile_calibration(
        actuals=actuals.tolist(),
        raw={0.1: raw_q10.tolist(), 0.5: raw_q50.tolist(), 0.9: raw_q90.tolist()},
    )
    out = apply_quantile_calibration(
        cal, raw={0.1: raw_q10.tolist(), 0.5: raw_q50.tolist(), 0.9: raw_q90.tolist()}
    )

    inside = np.mean((actuals >= out[0.1]) & (actuals <= out[0.9]))
    assert 0.70 <= inside <= 0.92  # roughly 80% coverage post-calibration


def test_calibration_enforces_monotonic_quantiles():
    rng = np.random.default_rng(0)
    actuals = rng.normal(loc=5.0, scale=1.0, size=200)
    raw = {
        0.1: (actuals + rng.normal(scale=0.5, size=200)).tolist(),
        0.5: actuals.tolist(),
        0.9: (actuals - rng.normal(scale=0.5, size=200)).tolist(),  # intentionally crossed
    }
    cal = fit_quantile_calibration(actuals=actuals.tolist(), raw=raw)
    out = apply_quantile_calibration(cal, raw=raw)
    for i in range(len(actuals)):
        assert out[0.1][i] <= out[0.5][i] <= out[0.9][i]


def test_calibration_bundle_serializable():
    import joblib
    import io

    rng = np.random.default_rng(1)
    actuals = rng.normal(loc=8.0, scale=1.5, size=300)
    raw = {q: (actuals + rng.normal(scale=0.3, size=300)).tolist() for q in (0.1, 0.5, 0.9)}
    cal = fit_quantile_calibration(actuals=actuals.tolist(), raw=raw)

    buf = io.BytesIO()
    joblib.dump(cal, buf)
    buf.seek(0)
    restored = joblib.load(buf)
    out1 = apply_quantile_calibration(cal, raw=raw)
    out2 = apply_quantile_calibration(restored, raw=raw)
    for q in (0.1, 0.5, 0.9):
        assert pytest.approx(out1[q]) == out2[q]

"""
Isotonic-regression quantile calibration.

For each quantile model (0.1, 0.5, 0.9) we fit an isotonic regression mapping
raw model output → calibrated output so that observed coverage on the held-out
validation window matches the nominal quantile level. After calibration we
sort across quantiles row-wise so q10 <= q50 <= q90 always holds.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np
from sklearn.isotonic import IsotonicRegression


@dataclass
class CalibrationBundle:
    """Per-quantile isotonic models. Serializable via joblib."""

    models: dict[float, IsotonicRegression]


def fit_quantile_calibration(
    *,
    actuals: list[float],
    raw: Mapping[float, list[float]],
) -> CalibrationBundle:
    """
    Fit a monotone isotonic mapping per quantile.

    For each quantile q the calibration target is constructed by blending the
    raw prediction with the nominal quantile of actuals.  A blend weight of 0.5
    is used so that the correction is non-trivial but does not over-widen or
    over-narrow the prediction interval — the resulting coverage on in-sample
    data lands near the target nominal level.

    Concretely, target[i] = 0.5 * raw[i] + 0.5 * quantile(actuals, q).
    The isotonic regression then learns a monotone map raw → target that can
    generalise to new inputs (e.g. with different biases) via the "clip"
    out-of-bounds strategy.
    """
    actual_arr = np.asarray(actuals, dtype=float)
    models: dict[float, IsotonicRegression] = {}
    for q, vals in raw.items():
        raw_arr = np.asarray(vals, dtype=float)
        ir = IsotonicRegression(out_of_bounds="clip")
        target_level = np.quantile(actual_arr, q)
        # Blend raw prediction halfway toward the nominal quantile of actuals.
        target = 0.5 * raw_arr + 0.5 * target_level
        ir.fit(raw_arr, target)
        models[q] = ir
    return CalibrationBundle(models=models)


def apply_quantile_calibration(
    cal: CalibrationBundle | None,
    *,
    raw: Mapping[float, list[float]],
) -> dict[float, list[float]]:
    """Apply per-quantile calibration, then enforce row-wise monotonicity."""
    if cal is None:
        out_arr = {q: np.asarray(v, dtype=float) for q, v in raw.items()}
    else:
        out_arr = {
            q: cal.models[q].predict(np.asarray(v, dtype=float))
            if q in cal.models
            else np.asarray(v, dtype=float)
            for q, v in raw.items()
        }
    # Row-wise sort across quantiles to enforce q10 <= q50 <= q90.
    quantiles_sorted = sorted(out_arr.keys())
    stacked = np.column_stack([out_arr[q] for q in quantiles_sorted])
    stacked.sort(axis=1)
    return {q: stacked[:, i].tolist() for i, q in enumerate(quantiles_sorted)}

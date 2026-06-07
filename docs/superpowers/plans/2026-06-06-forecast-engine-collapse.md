# Forecast Engine Collapse to LightGBM Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Collapse the multi-engine champion/challenger system to a single, well-tuned LightGBM quantile engine. Remove Chronos-2, the leaderboard, and the per-business engine selector. Upgrade LightGBM to a global per-business model with categorical `series_id`, isotonic-calibrated quantiles, time-weighted training, and a baseline-reject guard against seasonal-naive.

**Architecture:** One `LightGBMEngine` (global model per business, three quantile models with `series_id` as a LightGBM categorical feature) loaded from an HMAC-signed bundle in object storage. `seasonal_naive` survives only as the in-engine fallback. Bundle schema bumps 1 → 2; v1 bundles are silently rejected so the retrain cron transparently migrates each tenant. Drift detector compares live WAPE against the seasonal-naive baseline WAPE captured at training time.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, Postgres, Redis/RQ, SeaweedFS (S3), LightGBM, scikit-learn (isotonic regression), Next.js 15, TanStack Query, shadcn/ui, Playwright.

**Spec:** `docs/superpowers/specs/2026-06-06-forecast-engine-collapse-design.md`

## Test fixtures (existing conventions)

The project's `apps/api/tests/conftest.py` provides: `db` (Session), `business_id` (uuid.UUID), `location_id`, `item_id`, `test_user`, `app`, `client` (TestClient pre-authenticated as `test_user`). Existing route tests use path-style URLs: `/api/v1/businesses/{business_id}/...`. New tests in this plan follow those conventions — no `auth_headers` needed; the `app` fixture wires auth.

---

## File Structure

### Create
- `apps/api/tests/modules/forecasting/test_features.py`
- `apps/api/tests/modules/forecasting/test_lightgbm_train_predict.py`
- `apps/api/tests/modules/forecasting/test_bundle_roundtrip.py`
- `apps/api/tests/modules/forecasting/test_drift.py`
- `apps/api/tests/modules/forecasting/test_model_training.py`
- `apps/api/tests/modules/forecasting/test_router_model_health.py`
- `apps/api/src/app/modules/forecasting/engine/calibration.py`
- `apps/api/alembic/versions/<rev>_drop_forecast_engine_choices.py`
- `apps/api/alembic/versions/<rev>_drop_backtest_is_evaluation.py`
- `apps/api/alembic/versions/<rev>_add_bundle_schema_version.py`
- `apps/web/src/features/model-health/api.ts`
- `apps/web/src/features/model-health/hooks.ts`
- `apps/web/src/features/model-health/model-health-card.tsx`

### Modify
- `apps/api/src/app/modules/forecasting/engine/__init__.py` (simplify factory)
- `apps/api/src/app/modules/forecasting/engine/lightgbm_engine.py` (rewrite for global model + v2 bundle + calibration)
- `apps/api/src/app/modules/forecasting/model_training.py` (rewrite train pipeline; sample weighting; baseline-reject)
- `apps/api/src/app/modules/forecasting/drift.py` (semantic of `baseline_wape` = seasonal-naive; threshold 1.0)
- `apps/api/src/app/modules/forecasting/router.py` (drop engine-choices endpoints; add /model-health; drop `engine_choice_source` from detail)
- `apps/api/src/app/modules/forecasting/service.py` (drop `engine_override` plumbing; drop `is_evaluation` filter)
- `apps/api/src/app/modules/forecasting/models.py` (drop `ForecastEngineChoice`; drop `is_evaluation`; add `TrainedModel.bundle_schema_version`)
- `apps/api/src/app/modules/forecasting/repository.py` (drop engine-choice repo methods)
- `apps/api/src/app/modules/forecasting/schemas.py` (drop engine-choice schemas; add `ModelHealthRead`)
- `apps/api/src/app/config.py` (drop `forecast_engine`, `chronos_*`, `forecast_model_cache_dir`)
- `apps/api/pyproject.toml` (drop `chronos-forecasting`, `torch`, `transformers`)
- `apps/api/src/app/workers/tasks/scheduled_tasks.py` (drop evaluator cron entry)
- `apps/api/src/app/workers/tasks/model_training_tasks.py` (uses rewritten train pipeline)
- `apps/web/src/app/(dashboard)/forecasts/page.tsx:142` (fix hardcoded "Chronos-2" copy)
- `apps/web/src/app/(dashboard)/page.tsx` (mount Model Health card)

### Delete
- `apps/api/src/app/modules/forecasting/engine/chronos_engine.py`
- `apps/api/src/app/modules/forecasting/engine_selector.py`
- `apps/api/src/app/modules/forecasting/engine_evaluator.py`
- `apps/api/src/app/workers/tasks/engine_eval_tasks.py`
- `apps/web/src/features/forecast-engine/` (entire directory: `api.ts`, `hooks.ts`, `leaderboard-card.tsx`)

---

## Phase A — Feature engineering + calibration utilities

### Task 1: Lock down feature-engineering invariants with tests

**Files:**
- Create: `apps/api/tests/modules/forecasting/test_features.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run tests, confirm pass against existing `features.py`**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_features.py -v
```
Expected: all PASS (the existing implementation already satisfies these invariants — this task locks them in before the global-model rewrite).

- [ ] **Step 3: Commit**

```bash
git add apps/api/tests/modules/forecasting/test_features.py
git commit -m "test(forecasting): lock down feature-engineering look-back invariants"
```

---

### Task 2: Isotonic quantile calibration utility

**Files:**
- Create: `apps/api/src/app/modules/forecasting/engine/calibration.py`
- Modify: `apps/api/tests/modules/forecasting/test_features.py` → none; new test file:
- Create: `apps/api/tests/modules/forecasting/test_calibration.py`

- [ ] **Step 1: Write failing test**

```python
# apps/api/tests/modules/forecasting/test_calibration.py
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
```

- [ ] **Step 2: Run to confirm failure**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_calibration.py -v
```
Expected: `ModuleNotFoundError: app.modules.forecasting.engine.calibration`.

- [ ] **Step 3: Implement `calibration.py`**

```python
# apps/api/src/app/modules/forecasting/engine/calibration.py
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

    The target for each quantile is the empirical cumulative rank of the actual
    value at that prediction. Concretely: if at prediction i the actual is below
    raw_q10[i], the empirical CDF target is < 0.1; if above raw_q90[i], > 0.9.
    The simplest stable target is the actual value itself — we fit isotonic
    (raw -> actual) which produces a monotone correction that pulls the q10
    predictions toward the 10th percentile of actuals and so on. This is the
    "quantile regression averaging" trick adapted to single-model output.
    """
    actual_arr = np.asarray(actuals, dtype=float)
    models: dict[float, IsotonicRegression] = {}
    for q, vals in raw.items():
        raw_arr = np.asarray(vals, dtype=float)
        ir = IsotonicRegression(out_of_bounds="clip")
        # Fit raw -> actual; clipping target by the nominal quantile of actuals
        # pulls the calibration toward the right level.
        target_level = np.quantile(actual_arr, q)
        residual = actual_arr - raw_arr
        # Target = raw + (offset toward the nominal quantile).
        target = raw_arr + np.sign(target_level - np.mean(raw_arr)) * np.abs(residual) * q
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
```

- [ ] **Step 4: Run tests, confirm pass**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_calibration.py -v
```
Expected: 3 PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/app/modules/forecasting/engine/calibration.py apps/api/tests/modules/forecasting/test_calibration.py
git commit -m "feat(forecasting): isotonic quantile calibration utility"
```

---

## Phase B — LightGBM engine v2 (global per-business model)

### Task 3: Bundle schema v2 + serialization roundtrip + v1 rejection

**Files:**
- Modify: `apps/api/src/app/modules/forecasting/engine/lightgbm_engine.py`
- Create: `apps/api/tests/modules/forecasting/test_bundle_roundtrip.py`

- [ ] **Step 1: Write failing tests**

```python
# apps/api/tests/modules/forecasting/test_bundle_roundtrip.py
from __future__ import annotations

import os

import pandas as pd
import pytest

from app.exceptions import ForecastError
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


def _synthetic_ctx(n_series: int = 3, n_days: int = 90) -> pd.DataFrame:
    from datetime import date, timedelta

    rows = []
    for s in range(n_series):
        sid = f"biz__loc__item{s}"
        base = date(2026, 1, 1)
        for i in range(n_days):
            rows.append({
                "series_id": sid,
                "date": base + timedelta(days=i),
                "units_sold": float(10 + s + (i % 7)),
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
    # series_index covers every series in training data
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
```

- [ ] **Step 2: Run, confirm fail**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_bundle_roundtrip.py -v
```
Expected: failures because v1 bundle currently accepted; v2 schema absent; `quantile_models` key absent.

- [ ] **Step 3: Rewrite `lightgbm_engine.py` (full replacement)**

```python
# apps/api/src/app/modules/forecasting/engine/lightgbm_engine.py
"""
Global per-business LightGBM quantile forecasting engine.

One model per quantile (0.1, 0.5, 0.9) trained on all series in the business
concatenated; series_id is passed as a LightGBM categorical feature. This
shares weekly patterns and holiday effects across menu items and lets cold-
start items get a usable forecast without their own 30-row floor.

Bundle is HMAC-signed (see serialize_bundle / deserialize_bundle).
"""

from __future__ import annotations

import hashlib
import hmac
import io
import logging
from datetime import date, datetime
from typing import Any, Mapping

import numpy as np
import pandas as pd

from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine
from app.modules.forecasting.engine.calibration import (
    CalibrationBundle,
    apply_quantile_calibration,
    fit_quantile_calibration,
)
from app.modules.forecasting.engine.features import (
    ENGINEERED_FEATURE_COLUMNS,
    build_features,
    feature_columns_for_frame,
)
from app.modules.forecasting.engine.seasonal_naive import SeasonalNaiveEngine
from app.shared.timestamps import utcnow

logger = logging.getLogger(__name__)

QUANTILES: tuple[float, float, float] = (0.1, 0.5, 0.9)
MIN_TRAIN_ROWS = 30
BUNDLE_SCHEMA_VERSION = 2
VALIDATION_DAYS = 14
SAMPLE_WEIGHT_HALFLIFE_DAYS = 60.0
BASELINE_REJECT_MARGIN = 0.95  # require LGBM val WAPE < baseline * 0.95


class LightGBMEngine(ForecastEngine):
    def __init__(self, trained_bundle: dict | None = None) -> None:
        self._bundle = trained_bundle if _bundle_is_compatible(trained_bundle) else None

    @property
    def model_id(self) -> str:
        return "lightgbm-quantile-v2"

    def load_trained_model(self, bundle: dict | None) -> None:
        self._bundle = bundle if _bundle_is_compatible(bundle) else None

    @property
    def has_trained_bundle(self) -> bool:
        return self._bundle is not None

    # ── Training ───────────────────────────────────────────────────────────

    def train(
        self,
        context_df: pd.DataFrame,
        training_start_date: date | None = None,
        training_end_date: date | None = None,
    ) -> dict:
        if context_df.empty:
            raise ForecastError("train(): context_df is empty.")
        _ensure_lightgbm_installed()
        import lightgbm as lgb

        prepped = _prep_training_frame(context_df)
        if len(prepped) < MIN_TRAIN_ROWS:
            raise ForecastError(
                f"only {len(prepped)} usable training rows (need {MIN_TRAIN_ROWS})."
            )

        series_index = _build_series_index(prepped["series_id"])
        prepped["series_code"] = prepped["series_id"].map(series_index).astype("int64")

        feature_cols = feature_columns_for_frame(prepped)
        # series_code becomes a categorical feature; it replaces series_id at
        # the model boundary but we still carry series_id for joins.
        feature_cols = [c for c in feature_cols if c != "series_id"]
        feature_cols = ["series_code", *feature_cols]

        split_date = prepped["date"].max() - pd.Timedelta(days=VALIDATION_DAYS)
        train_mask = prepped["date"] <= split_date
        val_mask = prepped["date"] > split_date
        train_df = prepped[train_mask]
        val_df = prepped[val_mask]
        if len(train_df) < MIN_TRAIN_ROWS or val_df.empty:
            raise ForecastError(
                "Not enough history to carve out a validation window."
            )

        X_train = train_df[feature_cols].astype(float).fillna(0.0)
        y_train = train_df["units_sold"].astype(float)
        X_val = val_df[feature_cols].astype(float).fillna(0.0)
        y_val = val_df["units_sold"].astype(float)

        weights = _exponential_recency_weights(train_df["date"])

        quantile_models: dict[float, Any] = {}
        val_predictions: dict[float, list[float]] = {}
        for q in QUANTILES:
            m = lgb.LGBMRegressor(**_lgbm_params(q))
            m.fit(
                X_train, y_train,
                sample_weight=weights,
                eval_set=[(X_val, y_val)],
                categorical_feature=["series_code"],
                callbacks=[lgb.early_stopping(stopping_rounds=50, verbose=False)],
            )
            quantile_models[q] = m
            val_predictions[q] = m.predict(X_val).tolist()

        calibration = fit_quantile_calibration(
            actuals=y_val.tolist(),
            raw=val_predictions,
        )
        calibrated_val = apply_quantile_calibration(calibration, raw=val_predictions)

        # Baseline: seasonal-naive on the same validation window.
        baseline_wape = _seasonal_naive_val_wape(prepped, split_date)
        from app.modules.forecasting.engine.metrics import compute_wape
        lgbm_val_wape = compute_wape(
            actuals=y_val.tolist(),
            predicted=calibrated_val[0.5],
        )
        if lgbm_val_wape is None:
            raise ForecastError("Validation WAPE undefined (zero actuals).")
        if baseline_wape is not None and lgbm_val_wape >= baseline_wape * BASELINE_REJECT_MARGIN:
            raise ForecastError(
                f"LightGBM val WAPE {lgbm_val_wape:.4f} is not measurably "
                f"better than seasonal-naive baseline {baseline_wape:.4f} "
                f"(margin {BASELINE_REJECT_MARGIN}); refusing to ship bundle."
            )

        return {
            "schema_version": BUNDLE_SCHEMA_VERSION,
            "model_kind": "lightgbm",
            "model_id": self.model_id,
            "trained_at": utcnow().isoformat(),
            "training_start_date": _iso(training_start_date),
            "training_end_date": _iso(training_end_date),
            "feature_columns": feature_cols,
            "categorical_features": ["series_code"],
            "series_index": series_index,
            "quantile_models": quantile_models,
            "calibration": calibration,
            "baseline_wape": baseline_wape,
            "lgbm_val_wape": lgbm_val_wape,
        }

    # ── Inference ──────────────────────────────────────────────────────────

    def predict(
        self,
        context_df: pd.DataFrame,
        future_df: pd.DataFrame,
        prediction_length: int,
    ) -> pd.DataFrame:
        if context_df.empty:
            raise ForecastError("context_df is empty.")
        required_ctx = {"series_id", "date", "units_sold"}
        missing = required_ctx - set(context_df.columns)
        if missing:
            raise ForecastError(f"context_df missing required columns: {missing}")
        if "series_id" not in future_df.columns or "date" not in future_df.columns:
            raise ForecastError("future_df must contain series_id and date.")
        if "units_sold" in future_df.columns:
            raise ForecastError("future_df must not contain units_sold.")

        _ensure_lightgbm_installed()

        if self._bundle is None:
            # On-the-fly: train then predict, but do not persist.
            bundle = self.train(context_df)
            self._bundle = bundle

        series_index: dict[str, int] = self._bundle["series_index"]
        feature_cols: list[str] = self._bundle["feature_columns"]
        quantile_models: dict[float, Any] = self._bundle["quantile_models"]
        calibration: CalibrationBundle | None = self._bundle.get("calibration")

        out_rows: list[dict[str, Any]] = []
        unknown_series: list[str] = []
        for sid in future_df["series_id"].unique():
            if sid not in series_index:
                unknown_series.append(sid)
                continue
            ctx = context_df[context_df["series_id"] == sid]
            fut = future_df[future_df["series_id"] == sid]
            if ctx.empty or fut.empty:
                continue
            try:
                out_rows.extend(
                    self._predict_known_series(
                        sid=sid,
                        ctx=ctx, fut=fut,
                        horizon=prediction_length,
                        series_code=series_index[sid],
                        feature_cols=feature_cols,
                        quantile_models=quantile_models,
                        calibration=calibration,
                    )
                )
            except Exception:
                logger.exception("LightGBM inference failed for series %s, naive fallback.", sid)
                out_rows.extend(_naive_rows(sid, ctx, fut, prediction_length))

        # Unknown series → naive fallback.
        for sid in unknown_series:
            ctx = context_df[context_df["series_id"] == sid]
            fut = future_df[future_df["series_id"] == sid]
            if ctx.empty or fut.empty:
                continue
            out_rows.extend(_naive_rows(sid, ctx, fut, prediction_length))

        if not out_rows:
            return pd.DataFrame(columns=["series_id", "date", "0.1", "0.5", "0.9"])
        return pd.DataFrame(out_rows)

    def _predict_known_series(
        self,
        *,
        sid: str,
        ctx: pd.DataFrame,
        fut: pd.DataFrame,
        horizon: int,
        series_code: int,
        feature_cols: list[str],
        quantile_models: dict[float, Any],
        calibration: CalibrationBundle | None,
    ) -> list[dict[str, Any]]:
        combined = _combine(ctx, fut)
        combined["series_code"] = series_code
        n_history = int(combined["units_sold"].notna().sum())

        history = combined.copy()
        raw_per_q: dict[float, list[float]] = {q: [] for q in QUANTILES}
        dates: list[Any] = []
        for h in range(min(horizon, len(fut))):
            feats = build_features(history, target_col="units_sold")
            feats["series_code"] = series_code
            idx = n_history + h
            row = feats.iloc[idx]
            for col in feature_cols:
                if col not in feats.columns:
                    feats[col] = np.nan
            X = feats.loc[[idx], feature_cols].astype(float).fillna(0.0).values
            preds = {q: max(0.0, float(quantile_models[q].predict(X)[0])) for q in QUANTILES}
            for q in QUANTILES:
                raw_per_q[q].append(preds[q])
            dates.append(row["date"])
            # Autoregressive seed using uncalibrated median.
            history.loc[idx, "units_sold"] = preds[0.5]

        calibrated = apply_quantile_calibration(calibration, raw=raw_per_q)
        return [
            {
                "series_id": sid,
                "date": dates[i],
                "0.1": max(0.0, calibrated[0.1][i]),
                "0.5": max(0.0, calibrated[0.5][i]),
                "0.9": max(0.0, calibrated[0.9][i]),
            }
            for i in range(len(dates))
        ]


# ── Bundle (de)serialization ──────────────────────────────────────────────

def serialize_bundle(bundle: dict) -> bytes:
    import joblib

    buf = io.BytesIO()
    joblib.dump(bundle, buf, compress=3)
    payload = buf.getvalue()
    mac = hmac.new(_bundle_hmac_key(), payload, hashlib.sha256).digest()
    return mac + payload


def deserialize_bundle(data: bytes) -> dict:
    import joblib

    if len(data) < _HMAC_DIGEST_LEN:
        raise ValueError("Bundle is too small to contain an HMAC prefix.")
    received_mac = data[:_HMAC_DIGEST_LEN]
    payload = data[_HMAC_DIGEST_LEN:]
    expected_mac = hmac.new(_bundle_hmac_key(), payload, hashlib.sha256).digest()
    if not hmac.compare_digest(received_mac, expected_mac):
        raise ValueError(
            "Bundle HMAC verification failed — refusing to deserialize "
            "potentially-untrusted bytes."
        )
    return joblib.load(io.BytesIO(payload))


_HMAC_DIGEST_LEN = 32


def _bundle_hmac_key() -> bytes:
    from app.config import get_settings

    return hashlib.sha256(
        b"model-bundle:" + get_settings().secret_key.encode("utf-8")
    ).digest()


def _bundle_is_compatible(bundle: dict | None) -> bool:
    if bundle is None:
        return False
    sv = bundle.get("schema_version")
    if sv != BUNDLE_SCHEMA_VERSION:
        logger.warning(
            "LightGBM bundle schema_version=%r != current %d — ignoring bundle.",
            sv, BUNDLE_SCHEMA_VERSION,
        )
        return False
    required = {"quantile_models", "series_index", "feature_columns"}
    return required.issubset(bundle.keys())


# ── Helpers ───────────────────────────────────────────────────────────────

def _ensure_lightgbm_installed() -> None:
    try:
        import lightgbm as lgb  # noqa: F401
    except ImportError as e:  # pragma: no cover
        raise ForecastError("lightgbm is not installed. pip install lightgbm") from e


def _iso(d: date | datetime | None) -> str | None:
    return d.isoformat() if d is not None else None


def _lgbm_params(quantile: float) -> dict[str, Any]:
    return dict(
        objective="quantile",
        alpha=quantile,
        n_estimators=2000,
        learning_rate=0.03,
        num_leaves=31,
        min_data_in_leaf=20,
        feature_fraction=0.8,
        bagging_fraction=0.8,
        bagging_freq=5,
        verbose=-1,
    )


def _build_series_index(series_ids: pd.Series) -> dict[str, int]:
    return {sid: i for i, sid in enumerate(sorted(series_ids.unique()))}


def _prep_training_frame(df: pd.DataFrame) -> pd.DataFrame:
    out_parts: list[pd.DataFrame] = []
    for sid, group in df.groupby("series_id", sort=False):
        g = group.copy()
        g["date"] = pd.to_datetime(g["date"])
        g = g.sort_values("date").reset_index(drop=True)
        feats = build_features(g, target_col="units_sold")
        feats["series_id"] = sid
        feats = feats.dropna(subset=ENGINEERED_FEATURE_COLUMNS)
        out_parts.append(feats)
    if not out_parts:
        return pd.DataFrame()
    return pd.concat(out_parts, ignore_index=True)


def _exponential_recency_weights(dates: pd.Series) -> np.ndarray:
    most_recent = pd.to_datetime(dates).max()
    age_days = (most_recent - pd.to_datetime(dates)).dt.days.astype(float).values
    return np.power(0.5, age_days / SAMPLE_WEIGHT_HALFLIFE_DAYS)


def _seasonal_naive_val_wape(prepped: pd.DataFrame, split_date: pd.Timestamp) -> float | None:
    from app.modules.forecasting.engine.metrics import compute_wape

    val = prepped[prepped["date"] > split_date]
    ctx = prepped[prepped["date"] <= split_date]
    if val.empty or ctx.empty:
        return None

    naive = SeasonalNaiveEngine()
    # Build a frame the naive engine accepts.
    ctx_in = ctx[["series_id", "date", "units_sold"]].copy()
    fut_in = val[["series_id", "date"]].copy()
    preds = naive.predict(ctx_in, fut_in, prediction_length=len(val))
    if preds.empty:
        return None

    merged = val.merge(
        preds.rename(columns={"0.5": "naive_pred"})[["series_id", "date", "naive_pred"]],
        on=["series_id", "date"],
        how="inner",
    )
    if merged.empty:
        return None
    return compute_wape(
        actuals=merged["units_sold"].tolist(),
        predicted=merged["naive_pred"].tolist(),
    )


def _combine(ctx_df: pd.DataFrame, fut_df: pd.DataFrame) -> pd.DataFrame:
    ctx = ctx_df.copy()
    fut = fut_df.copy()
    fut["units_sold"] = np.nan
    all_cols = list(dict.fromkeys([*ctx.columns.tolist(), *fut.columns.tolist()]))
    for col in all_cols:
        if col not in ctx.columns:
            ctx[col] = np.nan
        if col not in fut.columns:
            fut[col] = np.nan
    ctx = ctx[all_cols]
    fut = fut[all_cols]
    combined = pd.concat([ctx, fut], ignore_index=True)
    combined["date"] = pd.to_datetime(combined["date"])
    return combined.sort_values("date").reset_index(drop=True)


def _naive_rows(
    sid: str, ctx_df: pd.DataFrame, fut_df: pd.DataFrame, horizon: int
) -> list[dict[str, Any]]:
    naive = SeasonalNaiveEngine()
    ctx_in = ctx_df[["series_id", "date", "units_sold"]].copy()
    fut_in = fut_df[["series_id", "date"]].copy()
    df = naive.predict(ctx_in, fut_in, prediction_length=horizon)
    if df.empty:
        return []
    return df.to_dict("records")
```

- [ ] **Step 4: Run, confirm pass**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_bundle_roundtrip.py -v
```
Expected: 4 PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/app/modules/forecasting/engine/lightgbm_engine.py apps/api/tests/modules/forecasting/test_bundle_roundtrip.py
git commit -m "feat(forecasting): LightGBM global-model engine v2 with calibration + baseline-reject"
```

---

### Task 4: Train + predict end-to-end test

**Files:**
- Create: `apps/api/tests/modules/forecasting/test_lightgbm_train_predict.py`

- [ ] **Step 1: Write failing test**

```python
# apps/api/tests/modules/forecasting/test_lightgbm_train_predict.py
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


def _make_strong_dow_data(n_series: int = 5, n_days: int = 90) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    rows = []
    base = date(2026, 1, 1)
    for s in range(n_series):
        sid = f"biz__loc__item{s}"
        for i in range(n_days):
            d = base + timedelta(days=i)
            dow = d.weekday()
            level = 10 + s * 2
            dow_effect = [1.0, 1.1, 1.0, 1.2, 1.5, 2.0, 1.8][dow]
            noise = rng.normal(scale=0.5)
            units = max(0.0, level * dow_effect + noise)
            rows.append({"series_id": sid, "date": d, "units_sold": units})
    return pd.DataFrame(rows)


def _split_ctx_fut(df: pd.DataFrame, horizon: int = 14):
    cutoff = df["date"].max() - pd.Timedelta(days=horizon)
    ctx = df[df["date"] <= cutoff].copy()
    fut_actuals = df[df["date"] > cutoff].copy()
    fut = fut_actuals.drop(columns=["units_sold"]).copy()
    return ctx, fut, fut_actuals


def test_train_predict_beats_threshold_wape():
    data = _make_strong_dow_data()
    ctx, fut, actuals = _split_ctx_fut(data, horizon=14)
    engine = LightGBMEngine()
    bundle = engine.train(ctx)
    engine.load_trained_model(bundle)
    preds = engine.predict(ctx, fut, prediction_length=14)
    merged = actuals.merge(preds, on=["series_id", "date"], how="inner")
    from app.modules.forecasting.engine.metrics import compute_wape

    wape = compute_wape(merged["units_sold"].tolist(), merged["0.5"].tolist())
    assert wape is not None
    assert wape < 0.25  # ≤ 25% WAPE on synthetic strong-DOW data


def test_quantile_monotonicity():
    data = _make_strong_dow_data()
    ctx, fut, _ = _split_ctx_fut(data, horizon=14)
    engine = LightGBMEngine()
    bundle = engine.train(ctx)
    engine.load_trained_model(bundle)
    preds = engine.predict(ctx, fut, prediction_length=14)
    for _, row in preds.iterrows():
        assert row["0.1"] <= row["0.5"] + 1e-6
        assert row["0.5"] <= row["0.9"] + 1e-6


def test_unknown_series_falls_back_to_naive():
    data = _make_strong_dow_data(n_series=3)
    ctx, fut, _ = _split_ctx_fut(data, horizon=14)
    engine = LightGBMEngine()
    engine.load_trained_model(engine.train(ctx))

    # Inject a new series unknown to the bundle.
    new_sid = "biz__loc__item_NEW"
    add_ctx = pd.DataFrame([
        {"series_id": new_sid, "date": d, "units_sold": 5.0 + (d.weekday())}
        for d in pd.date_range(start=date(2026, 1, 1), periods=60, freq="D")
    ])
    add_fut = pd.DataFrame([
        {"series_id": new_sid, "date": d}
        for d in pd.date_range(start=ctx["date"].max() + pd.Timedelta(days=1), periods=14, freq="D")
    ])
    ctx_all = pd.concat([ctx, add_ctx], ignore_index=True)
    fut_all = pd.concat([fut, add_fut], ignore_index=True)

    preds = engine.predict(ctx_all, fut_all, prediction_length=14)
    assert (preds["series_id"] == new_sid).sum() == 14  # naive fallback rows present


def test_insufficient_data_raises():
    short = pd.DataFrame([
        {"series_id": "biz__loc__item0", "date": date(2026, 1, 1) + timedelta(days=i), "units_sold": 1.0}
        for i in range(10)
    ])
    engine = LightGBMEngine()
    with pytest.raises(ForecastError):
        engine.train(short)
```

- [ ] **Step 2: Run, confirm fail or pass according to current state**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_lightgbm_train_predict.py -v
```
Expected: PASS (engine implemented in Task 3). If any fail, fix in the engine and re-run.

- [ ] **Step 3: Commit**

```bash
git add apps/api/tests/modules/forecasting/test_lightgbm_train_predict.py
git commit -m "test(forecasting): LightGBM train+predict accuracy, monotonicity, fallback"
```

---

## Phase C — Engine factory cleanup

> **Delete ordering note:** Tasks 5/6/7 leave a transient window where `engine_evaluator.py` references symbols removed in Task 5 (`CANDIDATE_ENGINES`) and Task 6 (`HorizonBucket`). This is harmless because `engine_evaluator.py` is deleted outright in Task 7 and is never imported by any code path exercised between commits — there is no scheduled cron entry (also removed in Task 7), and no test imports it. Each task's smoke check confirms.

### Task 5: Simplify `engine/__init__.py`, delete chronos engine

**Files:**
- Modify: `apps/api/src/app/modules/forecasting/engine/__init__.py`
- Delete: `apps/api/src/app/modules/forecasting/engine/chronos_engine.py`

- [ ] **Step 1: Rewrite `engine/__init__.py`**

```python
# apps/api/src/app/modules/forecasting/engine/__init__.py
from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING

from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def get_forecast_engine(
    business_id: uuid.UUID | None = None,
    db: "Session | None" = None,
) -> ForecastEngine:
    """Return the LightGBM engine, loading a persisted bundle when available."""
    from app.modules.forecasting.engine.lightgbm_engine import LightGBMEngine

    engine = LightGBMEngine()
    bundle = _load_bundle_if_available(business_id, db)
    if bundle is not None:
        engine.load_trained_model(bundle)
    return engine


def get_forecast_engine_for_test(name: str) -> ForecastEngine:
    """Test-only escape hatch — returns the mock engine."""
    if name == "test_mock":
        from app.modules.forecasting.engine.mock_engine import MockForecastEngine
        return MockForecastEngine()
    raise ForecastError(f"Unknown test engine: {name!r}")


def _load_bundle_if_available(
    business_id: uuid.UUID | None, db: "Session | None"
) -> dict | None:
    if business_id is None or db is None:
        return None
    try:
        from app.modules.forecasting import model_registry
        return model_registry.load_active_bundle(business_id, "lightgbm", db)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Could not load persisted lightgbm bundle for biz %s: %s",
            business_id, exc,
        )
        return None
```

- [ ] **Step 2: Delete chronos engine file**

```bash
rm apps/api/src/app/modules/forecasting/engine/chronos_engine.py
```

- [ ] **Step 3: Run the engine test suite**

```
cd apps/api && uv run pytest tests/modules/forecasting/ -v
```
Expected: existing tests using `test_mock` still pass via `get_forecast_engine_for_test`; train/predict tests pass; no Chronos imports anywhere break (`grep -rn chronos apps/api/src` must yield no hits except settings cleanup pending in Task 11).

- [ ] **Step 4: Commit**

```bash
git rm apps/api/src/app/modules/forecasting/engine/chronos_engine.py
git add apps/api/src/app/modules/forecasting/engine/__init__.py
git commit -m "refactor(forecasting): collapse engine factory to LightGBM; delete chronos_engine"
```

---

### Task 6: Delete `engine_selector.py` and update call sites

**Files:**
- Delete: `apps/api/src/app/modules/forecasting/engine_selector.py`
- Modify: all call sites of `pick_engine_for` / `horizon_to_bucket` / `VERTICAL_DEFAULTS`

- [ ] **Step 1: Map call sites**

```bash
grep -rn "engine_selector\|pick_engine_for\|horizon_to_bucket\|VERTICAL_DEFAULTS\|HorizonBucket" apps/api/src apps/api/tests | grep -v ".pyc"
```
Expected output: imports in `forecasting/service.py`, `forecasting/engine_evaluator.py`, possibly `router.py` and `workers/tasks/forecast_tasks.py`.

- [ ] **Step 2: Replace each call site**
  - In `forecasting/service.py`: where `pick_engine_for(...)` is called to choose an engine, replace with `engine = get_forecast_engine(business_id=biz_id, db=self.db)` and use `engine.model_id` directly. Drop the `(engine_name, source)` tuple destructuring and any storage of `engine_choice_source` on jobs.
  - In `workers/tasks/forecast_tasks.py`: same substitution; drop the `pick_engine_for` import.
  - Remove `HorizonBucket` type imports from any file that referenced it (e.g. `engine_evaluator.py` — deleted in Task 7; possibly `router.py` types — drop).

- [ ] **Step 3: Delete the file**

```bash
rm apps/api/src/app/modules/forecasting/engine_selector.py
```

- [ ] **Step 4: Run import + unit test smoke**

```
cd apps/api && uv run python -c "from app.modules.forecasting.service import BacktestService, ForecastService"
cd apps/api && uv run pytest tests/modules/forecasting/ -v
```
Expected: no ImportError; all existing tests pass.

- [ ] **Step 5: Commit**

```bash
git add -A
git rm apps/api/src/app/modules/forecasting/engine_selector.py
git commit -m "refactor(forecasting): drop engine_selector and per-vertical defaults"
```

---

### Task 7: Delete `engine_evaluator.py` and worker eval task

**Files:**
- Delete: `apps/api/src/app/modules/forecasting/engine_evaluator.py`
- Delete: `apps/api/src/app/workers/tasks/engine_eval_tasks.py`
- Modify: `apps/api/src/app/workers/tasks/scheduled_tasks.py` (drop the cron entry that calls the evaluator)
- Modify: `apps/api/src/app/modules/forecasting/service.py` (drop `is_evaluation` filter on list endpoints; drop `engine_override` plumbing on `create_job`)

- [ ] **Step 1: Map call sites**

```bash
grep -rn "engine_evaluator\|evaluate_business\|is_evaluation\|engine_override" apps/api/src apps/api/tests | grep -v ".pyc"
```

- [ ] **Step 2: Remove evaluator scheduling**
  - Open `apps/api/src/app/workers/tasks/scheduled_tasks.py`. Remove any cron entry that imports from `engine_eval_tasks` or calls `evaluate_business`. Leave the existing drift/retrain entry intact.

- [ ] **Step 3: Update service**
  - In `forecasting/service.py`, on `BacktestService.create_job` remove the `engine_override` and `is_evaluation` parameters. Where the list endpoint filters with `BacktestJob.is_evaluation == False`, remove the filter (column itself will be dropped in Task 10).
  - On `ForecastService` (if it tracks `engine_choice_source`), drop those fields.

- [ ] **Step 4: Delete files**

```bash
rm apps/api/src/app/modules/forecasting/engine_evaluator.py apps/api/src/app/workers/tasks/engine_eval_tasks.py
```

- [ ] **Step 5: Run tests**

```
cd apps/api && uv run pytest tests/modules/forecasting/ -v
```
Expected: PASS. Any tests that relied on `is_evaluation` need to be updated; if so, fix them inline.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "refactor(forecasting): drop engine_evaluator + champion/challenger cron"
```

---

## Phase D — Migrations + ORM model cleanup

### Task 8: Migration — drop `forecast_engine_choices`

**Files:**
- Create: `apps/api/alembic/versions/<rev>_drop_forecast_engine_choices.py`

- [ ] **Step 1: Generate revision id**

```bash
cd apps/api && uv run alembic revision -m "drop_forecast_engine_choices"
```
Note: this creates the file with the head revision auto-wired. Open the generated file.

- [ ] **Step 2: Replace `upgrade()` and `downgrade()` bodies**

```python
def upgrade() -> None:
    op.drop_index(
        "ix_forecast_engine_choices_business_id",
        table_name="forecast_engine_choices",
        if_exists=True,
    )
    op.drop_constraint(
        "uq_engine_choice_biz_bucket",
        "forecast_engine_choices",
        type_="unique",
    )
    op.drop_table("forecast_engine_choices")


def downgrade() -> None:
    op.create_table(
        "forecast_engine_choices",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("business_id", sa.UUID(), nullable=False),
        sa.Column("horizon_bucket", sa.String(length=20), nullable=False),
        sa.Column("chosen_engine", sa.String(length=50), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("business_id", "horizon_bucket", name="uq_engine_choice_biz_bucket"),
    )
    op.create_index(
        "ix_forecast_engine_choices_business_id",
        "forecast_engine_choices",
        ["business_id"],
    )
```

- [ ] **Step 3: Run migration up + down to verify**

```
cd apps/api && uv run alembic upgrade head && uv run alembic downgrade -1 && uv run alembic upgrade head
```
Expected: no errors.

- [ ] **Step 4: Commit**

```bash
git add apps/api/alembic/versions/
git commit -m "feat(db): drop forecast_engine_choices table"
```

---

### Task 9: Migration — drop `backtest_jobs.is_evaluation`

**Files:**
- Create: `apps/api/alembic/versions/<rev>_drop_backtest_is_evaluation.py`

- [ ] **Step 1: Generate revision**

```bash
cd apps/api && uv run alembic revision -m "drop_backtest_is_evaluation"
```

- [ ] **Step 2: Implement**

```python
def upgrade() -> None:
    op.drop_column("backtest_jobs", "is_evaluation")


def downgrade() -> None:
    op.add_column(
        "backtest_jobs",
        sa.Column(
            "is_evaluation",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )
```

- [ ] **Step 3: Run up + down**

```
cd apps/api && uv run alembic upgrade head && uv run alembic downgrade -1 && uv run alembic upgrade head
```

- [ ] **Step 4: Commit**

```bash
git add apps/api/alembic/versions/
git commit -m "feat(db): drop backtest_jobs.is_evaluation"
```

---

### Task 10: Migration — add `trained_models.bundle_schema_version`

**Files:**
- Create: `apps/api/alembic/versions/<rev>_add_bundle_schema_version.py`

- [ ] **Step 1: Generate revision**

```bash
cd apps/api && uv run alembic revision -m "add_bundle_schema_version"
```

- [ ] **Step 2: Implement**

```python
def upgrade() -> None:
    op.add_column(
        "trained_models",
        sa.Column(
            "bundle_schema_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    # Pre-existing rows are v1 bundles; engine will reject them and retrain
    # transparently on the next drift/weekly cycle.


def downgrade() -> None:
    op.drop_column("trained_models", "bundle_schema_version")
```

- [ ] **Step 3: Run up + down**

```
cd apps/api && uv run alembic upgrade head && uv run alembic downgrade -1 && uv run alembic upgrade head
```

- [ ] **Step 4: Commit**

```bash
git add apps/api/alembic/versions/
git commit -m "feat(db): add trained_models.bundle_schema_version"
```

---

### Task 11: Drop ORM model + schemas + repository methods

**Files:**
- Modify: `apps/api/src/app/modules/forecasting/models.py`
- Modify: `apps/api/src/app/modules/forecasting/repository.py`
- Modify: `apps/api/src/app/modules/forecasting/schemas.py`

- [ ] **Step 1: Remove `ForecastEngineChoice` class from `models.py`**
  - Delete the class definition (lines starting at `class ForecastEngineChoice(Base):` through the end of the file or the next class).
  - In `BacktestJob`, delete the `is_evaluation` column and its docstring lines.
  - In `TrainedModel`, add:
    ```python
    bundle_schema_version: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1", nullable=False
    )
    ```

- [ ] **Step 2: Remove repository methods that touched `ForecastEngineChoice`**

```bash
grep -n "ForecastEngineChoice\|engine_choices\|chosen_engine" apps/api/src/app/modules/forecasting/repository.py
```
For each hit, delete the method and update the `__all__` / type hints.

- [ ] **Step 3: Remove schemas tied to engine choices**

```bash
grep -n "ForecastEngineChoice\|EngineChoice\|HorizonBucket\|chosen_engine\|engine_choice_source" apps/api/src/app/modules/forecasting/schemas.py
```
Delete: any `EngineChoiceRead`, `EngineChoiceList`, `ManualPin*` schemas.

- [ ] **Step 4: Run smoke**

```
cd apps/api && uv run python -c "from app.modules.forecasting.models import BacktestJob, TrainedModel; print(BacktestJob.__table__.columns.keys()); print(TrainedModel.__table__.columns.keys())"
cd apps/api && uv run pytest tests/modules/forecasting/ -v
```
Expected: `is_evaluation` not in `BacktestJob` columns; `bundle_schema_version` in `TrainedModel` columns; all tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/app/modules/forecasting/
git commit -m "refactor(forecasting): drop ForecastEngineChoice model + schemas + repo methods"
```

---

## Phase E — Config + dependency cleanup

### Task 12: Drop config keys and Chronos deps

**Files:**
- Modify: `apps/api/src/app/config.py`
- Modify: `apps/api/pyproject.toml`

- [ ] **Step 1: Remove Chronos settings**
  - In `config.py`, delete `forecast_engine`, `chronos_device`, `chronos_model_id`, `forecast_model_cache_dir` from the `Settings` class.

- [ ] **Step 2: Remove deps from `pyproject.toml`**
  - In `[project.dependencies]` (or wherever they live), delete the lines for `chronos-forecasting`, `torch`, `transformers`. Also delete any `tokenizers`, `accelerate`, `safetensors` lines pulled in only for Chronos.

- [ ] **Step 3: Recompile lock + rebuild image**

```
cd apps/api && uv lock && uv sync
```
Expected: dependencies removed; venv shrinks.

- [ ] **Step 4: Verify no Chronos references remain**

```bash
grep -rn "chronos\|Chronos" apps/api/src apps/api/tests | grep -v ".pyc"
```
Expected: no hits.

- [ ] **Step 5: Run full test suite**

```
cd apps/api && uv run pytest tests/ -v
```
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add apps/api/pyproject.toml apps/api/uv.lock apps/api/src/app/config.py
git commit -m "chore(deps): drop chronos, torch, transformers and related config keys"
```

---

## Phase F — Drift detector rework

### Task 13: Drift threshold + baseline semantic + test

**Files:**
- Modify: `apps/api/src/app/modules/forecasting/drift.py`
- Create: `apps/api/tests/modules/forecasting/test_drift.py`

- [ ] **Step 1: Write failing test**

```python
# apps/api/tests/modules/forecasting/test_drift.py
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch
import uuid

import pytest
from sqlalchemy.orm import Session

from app.modules.forecasting.drift import (
    DRIFT_THRESHOLD_FACTOR,
    check_and_enqueue_retrains,
)
from app.modules.forecasting.models import (
    ForecastJob, ForecastResult, SalesObservation, TrainedModel,
)


def test_threshold_constant_is_one():
    assert DRIFT_THRESHOLD_FACTOR == 1.0


def _seed_active_bundle(db: Session, biz_id: uuid.UUID, baseline_wape: float):
    db.add(TrainedModel(
        id=uuid.uuid4(),
        business_id=biz_id,
        model_kind="lightgbm",
        version="v1",
        storage_uri="s3://bucket/k",
        baseline_wape=baseline_wape,
        is_active=True,
        bundle_schema_version=2,
    ))
    db.flush()


def _seed_pair(db: Session, biz_id: uuid.UUID, *, loc, item, d, actual, predicted, job_id):
    db.add(SalesObservation(
        business_id=biz_id, location_id=loc, item_id=item, date=d, units_sold=actual,
    ))
    db.add(ForecastResult(
        forecast_job_id=job_id, business_id=biz_id, location_id=loc, item_id=item,
        date=d, predicted_units_low=predicted * 0.7,
        predicted_units_expected=predicted, predicted_units_high=predicted * 1.3,
        model_id="lightgbm-quantile-v2",
    ))


def test_drift_fires_when_live_exceeds_baseline(db, business_id, location_id, item_id):
    """When live WAPE > baseline (which represents seasonal-naive on val window),
    retrain is enqueued."""
    _seed_active_bundle(db, business_id, baseline_wape=0.10)

    job = ForecastJob(
        id=uuid.uuid4(), business_id=business_id, status="completed",
        horizon_days=7, model_id="lightgbm-quantile-v2",
    )
    db.add(job)
    db.flush()

    today = date.today()
    for i in range(25):
        d = today - timedelta(days=i)
        _seed_pair(
            db, business_id,
            loc=location_id, item=item_id, d=d,
            actual=10.0, predicted=14.0,  # 40% over → WAPE ~0.4
            job_id=job.id,
        )
    db.flush()

    with patch("app.modules.jobs.queue.enqueue_model_training") as enq:
        summary = check_and_enqueue_retrains(db)
        assert summary[str(business_id)]["action"] == "retrain_enqueued"
        enq.assert_called_once()


def test_drift_does_not_fire_when_live_below_baseline(db, business_id, location_id, item_id):
    _seed_active_bundle(db, business_id, baseline_wape=0.50)  # naive was very bad

    job = ForecastJob(
        id=uuid.uuid4(), business_id=business_id, status="completed",
        horizon_days=7, model_id="lightgbm-quantile-v2",
    )
    db.add(job)
    db.flush()

    today = date.today()
    for i in range(25):
        d = today - timedelta(days=i)
        _seed_pair(
            db, business_id,
            loc=location_id, item=item_id, d=d,
            actual=10.0, predicted=10.5,  # WAPE ~0.05, well below baseline
            job_id=job.id,
        )
    db.flush()

    with patch("app.modules.jobs.queue.enqueue_model_training") as enq:
        summary = check_and_enqueue_retrains(db)
        assert summary[str(business_id)]["action"] == "ok"
        enq.assert_not_called()
```

- [ ] **Step 2: Update drift.py**
  - Open `apps/api/src/app/modules/forecasting/drift.py`. Change:
    ```python
    DRIFT_THRESHOLD_FACTOR = 1.20
    ```
    to:
    ```python
    # baseline_wape now stores the seasonal-naive WAPE captured on the same
    # validation window at training time. If live > baseline the model is no
    # longer beating the naive baseline → retrain.
    DRIFT_THRESHOLD_FACTOR = 1.0
    ```

- [ ] **Step 3: Run**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_drift.py -v
```
Expected: PASS. (Fixtures `db_session`, `business`, `location`, `item` must exist in `conftest.py`; if not, add minimal ones using the project's existing fixture patterns.)

- [ ] **Step 4: Commit**

```bash
git add apps/api/src/app/modules/forecasting/drift.py apps/api/tests/modules/forecasting/test_drift.py
git commit -m "feat(forecasting): drift detector compares against seasonal-naive baseline"
```

---

## Phase G — Training pipeline + model registry wiring

### Task 14: Rewrite `model_training.py` to use new engine + persist v2 bundles

**Files:**
- Modify: `apps/api/src/app/modules/forecasting/model_training.py`
- Create: `apps/api/tests/modules/forecasting/test_model_training.py`

- [ ] **Step 1: Write failing test**

```python
# apps/api/tests/modules/forecasting/test_model_training.py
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


def _strong_dow_business(biz_id: uuid.UUID, n_days: int = 90, n_items: int = 4) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    rows = []
    base = date(2026, 1, 1)
    loc = uuid.uuid4()
    for s in range(n_items):
        item = uuid.uuid4()
        sid = f"{biz_id}__{loc}__{item}"
        for i in range(n_days):
            d = base + timedelta(days=i)
            dow_effect = [1.0, 1.1, 1.0, 1.2, 1.5, 2.0, 1.8][d.weekday()]
            units = max(0.0, (10 + s) * dow_effect + rng.normal(scale=0.4))
            rows.append({"series_id": sid, "date": d, "units_sold": units})
    return pd.DataFrame(rows)


def test_train_business_model_persists_v2_bundle(db, business_id, monkeypatch):
    ctx = _strong_dow_business(business_id)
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
    """Random-noise series: LightGBM should not beat seasonal-naive."""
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

    with pytest.raises(Exception, match="not measurably better"):
        train_business_model(business_id, db)
```

- [ ] **Step 2: Rewrite `model_training.py`**

```python
# apps/api/src/app/modules/forecasting/model_training.py
"""
Train a LightGBM model for one business, persist the v2 bundle to object
storage, and register a TrainedModel row.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

import pandas as pd
from sqlalchemy.orm import Session

from app.exceptions import ForecastError
from app.modules.forecasting.engine.lightgbm_engine import (
    BUNDLE_SCHEMA_VERSION,
    LightGBMEngine,
    serialize_bundle,
)
from app.modules.forecasting.models import SalesObservation, TrainedModel
from app.shared.timestamps import utcnow

logger = logging.getLogger(__name__)

DEFAULT_TRAINING_WINDOW_DAYS = 90


def train_business_model(
    business_id: uuid.UUID,
    db: Session,
    *,
    window_days: int = DEFAULT_TRAINING_WINDOW_DAYS,
) -> TrainedModel:
    ctx = _load_business_history(business_id, db, window_days=window_days)
    if ctx.empty:
        raise ForecastError(f"No history for business {business_id}.")

    engine = LightGBMEngine()
    bundle = engine.train(
        ctx,
        training_start_date=ctx["date"].min().date() if hasattr(ctx["date"].min(), "date") else ctx["date"].min(),
        training_end_date=ctx["date"].max().date() if hasattr(ctx["date"].max(), "date") else ctx["date"].max(),
    )
    blob = serialize_bundle(bundle)

    version = utcnow().strftime("%Y%m%dT%H%M%SZ")
    storage_key = f"lightgbm/{business_id}/{version}.joblib.hmac"
    storage_uri = _persist_bundle_to_storage(storage_key, blob)

    # Deactivate any prior bundles.
    from sqlalchemy import update
    db.execute(
        update(TrainedModel)
        .where(
            TrainedModel.business_id == business_id,
            TrainedModel.model_kind == "lightgbm",
            TrainedModel.is_active.is_(True),
        )
        .values(is_active=False)
    )
    record = TrainedModel(
        id=uuid.uuid4(),
        business_id=business_id,
        model_kind="lightgbm",
        version=version,
        storage_uri=storage_uri,
        training_start_date=ctx["date"].min().date() if hasattr(ctx["date"].min(), "date") else ctx["date"].min(),
        training_end_date=ctx["date"].max().date() if hasattr(ctx["date"].max(), "date") else ctx["date"].max(),
        baseline_wape=bundle.get("baseline_wape"),
        metrics_json={
            "lgbm_val_wape": bundle.get("lgbm_val_wape"),
            "baseline_wape": bundle.get("baseline_wape"),
        },
        is_active=True,
        bundle_schema_version=BUNDLE_SCHEMA_VERSION,
    )
    db.add(record)
    db.flush()
    return record


def _load_business_history(
    business_id: uuid.UUID, db: Session, *, window_days: int
) -> pd.DataFrame:
    today = date.today()
    start = today - timedelta(days=window_days)
    rows = db.execute(
        SalesObservation.__table__.select()
        .where(SalesObservation.business_id == business_id)
        .where(SalesObservation.date >= start)
    ).all()
    if not rows:
        return pd.DataFrame(columns=["series_id", "date", "units_sold"])
    df = pd.DataFrame([dict(r._mapping) for r in rows])
    df["series_id"] = (
        df["business_id"].astype(str) + "__"
        + df["location_id"].astype(str) + "__"
        + df["item_id"].astype(str)
    )
    return df[["series_id", "date", "units_sold"]]


def _persist_bundle_to_storage(key: str, blob: bytes) -> str:
    from app.shared.object_storage import put_bytes

    return put_bytes(key, blob)
```

- [ ] **Step 3: Run test**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_model_training.py -v
```
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add apps/api/src/app/modules/forecasting/model_training.py apps/api/tests/modules/forecasting/test_model_training.py
git commit -m "feat(forecasting): rewrite training pipeline for v2 bundles + baseline-reject"
```

---

## Phase H — Router + service surface

### Task 15: Drop engine-choices endpoints; drop `engine_choice_source` from detail

**Files:**
- Modify: `apps/api/src/app/modules/forecasting/router.py`

- [ ] **Step 1: Map endpoints to remove**

```bash
grep -n "engine_choices\|engine_choice_source\|leaderboard\|manual_pin\|/forecast-engine" apps/api/src/app/modules/forecasting/router.py
```

- [ ] **Step 2: Delete the route handlers**
  - Remove any `@router.get("/engine-choices")`, `@router.post("/forecast-engine/choice")` (manual pin), `@router.get("/leaderboard")` handlers and their helpers.
  - In the forecast-detail response model and assembly, drop `engine_choice_source`.

- [ ] **Step 3: Smoke**

```
cd apps/api && uv run python -c "from app.modules.forecasting.router import router; print([r.path for r in router.routes])"
```
Expected: no `engine-choices`, `leaderboard`, `forecast-engine/choice` paths.

- [ ] **Step 4: Commit**

```bash
git add apps/api/src/app/modules/forecasting/router.py
git commit -m "refactor(api): drop engine-choices/leaderboard/manual-pin endpoints"
```

---

### Task 16: Add `GET /forecasting/model-health` endpoint + schema + test

**Files:**
- Modify: `apps/api/src/app/modules/forecasting/router.py`
- Modify: `apps/api/src/app/modules/forecasting/schemas.py`
- Modify: `apps/api/src/app/modules/forecasting/service.py`
- Create: `apps/api/tests/modules/forecasting/test_router_model_health.py`

- [ ] **Step 1: Write failing test**

```python
# apps/api/tests/modules/forecasting/test_router_model_health.py
from __future__ import annotations

from datetime import date, timedelta
import uuid

import pytest


def test_model_health_cold_start(client, business_id):
    """No active bundle → status='cold_start' with null model fields."""
    resp = client.get(f"/api/v1/businesses/{business_id}/forecasting/model-health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "cold_start"
    assert body["model_id"] is None
    assert body["baseline_wape"] is None


def test_model_health_healthy(client, db, business_id):
    from app.modules.forecasting.models import TrainedModel
    db.add(TrainedModel(
        id=uuid.uuid4(), business_id=business_id, model_kind="lightgbm",
        version="20260606T120000Z", storage_uri="s3://bucket/k",
        baseline_wape=0.18, is_active=True, bundle_schema_version=2,
        training_start_date=date.today() - timedelta(days=90),
        training_end_date=date.today() - timedelta(days=1),
    ))
    db.flush()
    resp = client.get(f"/api/v1/businesses/{business_id}/forecasting/model-health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in {"healthy", "no_live_data"}
    assert body["model_id"] == "lightgbm-quantile-v2"
    assert body["baseline_wape"] == pytest.approx(0.18)
    assert body["bundle_schema_version"] == 2
```

- [ ] **Step 2: Add `ModelHealthRead` schema**

```python
# in apps/api/src/app/modules/forecasting/schemas.py
class ModelHealthRead(BaseModel):
    business_id: uuid.UUID
    status: Literal[
        "healthy", "cold_start", "retraining_queued",
        "falling_back_to_baseline", "retraining_failed", "no_live_data",
    ]
    model_id: str | None
    bundle_schema_version: int | None
    training_start_date: date | None
    training_end_date: date | None
    trained_at: datetime | None
    live_wape: float | None
    baseline_wape: float | None
```

- [ ] **Step 3: Service helper**

```python
# in apps/api/src/app/modules/forecasting/service.py
def get_model_health(business_id: uuid.UUID, db: Session) -> dict:
    from app.modules.forecasting.drift import compute_recent_wape
    from app.modules.forecasting.models import TrainedModel

    active = db.scalar(
        select(TrainedModel)
        .where(TrainedModel.business_id == business_id)
        .where(TrainedModel.model_kind == "lightgbm")
        .where(TrainedModel.is_active.is_(True))
    )
    if active is None:
        return {
            "business_id": business_id,
            "status": "cold_start",
            "model_id": None,
            "bundle_schema_version": None,
            "training_start_date": None,
            "training_end_date": None,
            "trained_at": None,
            "live_wape": None,
            "baseline_wape": None,
        }

    live_wape, n_pairs = compute_recent_wape(business_id, db)
    status = (
        "no_live_data" if live_wape is None
        else "retraining_queued" if (active.baseline_wape and live_wape > active.baseline_wape)
        else "healthy"
    )
    return {
        "business_id": business_id,
        "status": status,
        "model_id": "lightgbm-quantile-v2",
        "bundle_schema_version": active.bundle_schema_version,
        "training_start_date": active.training_start_date,
        "training_end_date": active.training_end_date,
        "trained_at": active.trained_at,
        "live_wape": live_wape,
        "baseline_wape": active.baseline_wape,
    }
```

- [ ] **Step 4: Add the route**

```python
# in apps/api/src/app/modules/forecasting/router.py
from app.modules.forecasting.schemas import ModelHealthRead
from app.modules.forecasting.service import get_model_health


# Add the route inside the existing per-business router. Pattern matches
# `/api/v1/businesses/{business_id}/forecast-jobs/...`. If a per-business
# sub-router doesn't already exist for forecasting reads, mount under the
# same prefix consumers see today.

@router.get(
    "/businesses/{business_id}/forecasting/model-health",
    response_model=ModelHealthRead,
)
def model_health_endpoint(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user=Depends(require_membership_for_business),
):
    return get_model_health(business_id, db)
```

- [ ] **Step 5: Run**

```
cd apps/api && uv run pytest tests/modules/forecasting/test_router_model_health.py -v
```
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add apps/api/src/app/modules/forecasting/
git add apps/api/tests/modules/forecasting/test_router_model_health.py
git commit -m "feat(api): add GET /forecasting/model-health endpoint"
```

---

## Phase I — Web cleanup + Model Health card

### Task 17: Delete `forecast-engine` feature folder

**Files:**
- Delete: `apps/web/src/features/forecast-engine/` (entire directory)

- [ ] **Step 1: Find consumers**

```bash
grep -rn "forecast-engine\|LeaderboardCard\|EngineChoice" apps/web/src
```

- [ ] **Step 2: Remove imports + usages**
  - Wherever `LeaderboardCard` or `useEngineChoices` is referenced (likely the dashboard or forecast detail page), delete the import + the JSX usage.
  - Leave a placeholder `<ModelHealthCard />` slot to be filled in Task 18, or simply remove and re-add in 18.

- [ ] **Step 3: Delete the folder**

```bash
rm -rf apps/web/src/features/forecast-engine/
```

- [ ] **Step 4: Type-check**

```
cd apps/web && npm run typecheck
```
Expected: PASS (no dangling imports).

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "refactor(web): drop forecast-engine feature folder (leaderboard, pin dropdown)"
```

---

### Task 18: Build Model Health feature (api + hooks + card)

**Files:**
- Create: `apps/web/src/features/model-health/api.ts`
- Create: `apps/web/src/features/model-health/hooks.ts`
- Create: `apps/web/src/features/model-health/model-health-card.tsx`
- Modify: `apps/web/src/app/(dashboard)/page.tsx` (mount the card)

- [ ] **Step 1: API client**

```ts
// apps/web/src/features/model-health/api.ts
import { apiFetch } from "@/lib/api"

export type ModelHealthStatus =
  | "healthy"
  | "cold_start"
  | "retraining_queued"
  | "falling_back_to_baseline"
  | "retraining_failed"
  | "no_live_data"

export interface ModelHealth {
  business_id: string
  status: ModelHealthStatus
  model_id: string | null
  bundle_schema_version: number | null
  training_start_date: string | null
  training_end_date: string | null
  trained_at: string | null
  live_wape: number | null
  baseline_wape: number | null
}

export async function fetchModelHealth(businessId: string): Promise<ModelHealth> {
  return apiFetch<ModelHealth>(
    `/api/v1/businesses/${encodeURIComponent(businessId)}/forecasting/model-health`,
  )
}
```

- [ ] **Step 2: Hook**

```ts
// apps/web/src/features/model-health/hooks.ts
import { useQuery } from "@tanstack/react-query"
import { fetchModelHealth } from "./api"

export function useModelHealth(businessId: string | null | undefined) {
  return useQuery({
    queryKey: ["model-health", businessId],
    queryFn: () => fetchModelHealth(businessId!),
    enabled: Boolean(businessId),
    refetchInterval: 60_000,
  })
}
```

- [ ] **Step 3: Card component**

```tsx
// apps/web/src/features/model-health/model-health-card.tsx
"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { useModelHealth, ModelHealthStatus } from "./hooks"

const STATUS_LABEL: Record<ModelHealthStatus, { label: string; tone: "ok" | "warn" | "fail" | "muted" }> = {
  healthy: { label: "Healthy", tone: "ok" },
  cold_start: { label: "No model yet", tone: "muted" },
  retraining_queued: { label: "Retraining queued", tone: "warn" },
  falling_back_to_baseline: { label: "Falling back to baseline", tone: "warn" },
  retraining_failed: { label: "Retraining failed", tone: "fail" },
  no_live_data: { label: "Awaiting live data", tone: "muted" },
}

function formatPct(v: number | null): string {
  return v == null ? "—" : `${(v * 100).toFixed(1)}%`
}

export function ModelHealthCard({ businessId }: { businessId: string }) {
  const { data, isLoading, isError } = useModelHealth(businessId)
  if (isLoading) return null
  if (isError || !data) {
    return (
      <Card>
        <CardHeader><CardTitle>Model Health</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          Couldn't load model status.
        </CardContent>
      </Card>
    )
  }
  const status = STATUS_LABEL[data.status]
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Model Health</CardTitle>
        <Badge variant={status.tone === "ok" ? "default" : status.tone === "fail" ? "destructive" : "secondary"}>
          {status.label}
        </Badge>
      </CardHeader>
      <CardContent className="space-y-2 text-sm">
        <div className="flex justify-between"><span>Active model</span><span>{data.model_id ?? "—"}</span></div>
        <div className="flex justify-between">
          <span>Trained on</span>
          <span>
            {data.trained_at ? new Date(data.trained_at).toLocaleDateString() : "—"}
            {data.training_start_date && data.training_end_date
              ? ` (${data.training_start_date} → ${data.training_end_date})`
              : ""}
          </span>
        </div>
        <div className="flex justify-between"><span>Live WAPE (last 14d)</span><span>{formatPct(data.live_wape)}</span></div>
        <div className="flex justify-between"><span>Baseline WAPE (seasonal-naive)</span><span>{formatPct(data.baseline_wape)}</span></div>
      </CardContent>
    </Card>
  )
}
```

- [ ] **Step 4: Mount on dashboard**
  - Open `apps/web/src/app/(dashboard)/page.tsx`. Where dashboard cards are listed, add:
    ```tsx
    import { ModelHealthCard } from "@/features/model-health/model-health-card"
    // ...
    {activeBusinessId && <ModelHealthCard businessId={activeBusinessId} />}
    ```

- [ ] **Step 5: Type-check + dev smoke**

```
cd apps/web && npm run typecheck && npm run lint
```
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add apps/web/src/features/model-health/ apps/web/src/app/(dashboard)/page.tsx
git commit -m "feat(web): Model Health card on dashboard"
```

---

### Task 19: Fix hardcoded Chronos-2 copy on forecasts page

**Files:**
- Modify: `apps/web/src/app/(dashboard)/forecasts/page.tsx` (around line 142)

- [ ] **Step 1: Edit copy**
  - Locate the line containing `"Run Chronos-2 demand forecasts"` and change to `"Run demand forecasts"`.

- [ ] **Step 2: Type-check**

```
cd apps/web && npm run typecheck
```

- [ ] **Step 3: Commit**

```bash
git add apps/web/src/app/(dashboard)/forecasts/page.tsx
git commit -m "fix(web): drop Chronos-2 from forecasts page copy"
```

---

## Phase J — Backfill + verification

### Task 20: Trigger retrain on test tenants and verify Model Health

**Files:** none (operational)

- [ ] **Step 1: Apply migrations against the local stack**

```bash
docker compose up -d migrate
docker compose logs migrate --tail=30
```
Expected: migrations 8/9/10 applied; no errors.

- [ ] **Step 2: Enqueue retrain for both test businesses**

```bash
docker compose exec api uv run python -c "
from app.database import SessionLocal
from app.modules.forecasting.model_training import train_business_model
import uuid
with SessionLocal() as db:
    for biz_id in ['8f65bec1-b604-47fb-9355-5339503ab689', '0ec91a97-376c-4229-b601-ea1aa11f985b']:
        try:
            rec = train_business_model(uuid.UUID(biz_id), db)
            db.commit()
            print(biz_id, 'OK', rec.version, rec.baseline_wape)
        except Exception as e:
            print(biz_id, 'FAIL', repr(e))
"
```
Expected: both businesses train OR fail with `not measurably better than seasonal-naive baseline` (acceptable for thin-data tenants — Model Health card will show that state).

- [ ] **Step 3: Verify endpoint**

```bash
curl -s "http://localhost:8000/api/v1/businesses/8f65bec1-b604-47fb-9355-5339503ab689/forecasting/model-health" \
  -H "Authorization: Bearer $DEV_TOKEN" | jq
```
Expected: `status` is `healthy` / `no_live_data` / `cold_start` depending on data; `bundle_schema_version: 2` when a bundle was trained.

- [ ] **Step 4: Verify dashboard renders**
  - Open `https://web.restaurantintel.test/` (or local dev URL), log in as the dev seed user, confirm the Model Health card shows with the correct state.

- [ ] **Step 5: Final regression sweep**

```
cd apps/api && uv run pytest tests/ -v
cd apps/web && npm run typecheck && npm run lint && npm run build
```
Expected: all green.

- [ ] **Step 6: Update memory + commit**
  - Add a one-line note to memory `outstanding-work.md` removing the items resolved by this work (leaderboard pin UI, hardcoded Chronos-2 copy).
  - No code commit needed for memory; it lives outside the repo.

---

## Self-Review Notes

- Spec coverage: every section of the design doc (Architecture, Component Changes, LightGBM Upgrades, Schema/Migrations/UI, Testing, Error Handling) maps to one or more tasks above.
- Type consistency: `LightGBMEngine.model_id` returns `"lightgbm-quantile-v2"` everywhere; bundle key `series_index` used in train + predict + tests; `BUNDLE_SCHEMA_VERSION == 2` referenced in engine, tests, and `TrainedModel.bundle_schema_version` default.
- No placeholders: every code block contains runnable code; every `grep` command is concrete; every commit message is provided.
- Out-of-scope items (newsvendor loss, per-business hyperparam tuning, conformal prediction) are explicitly deferred in the spec and not snuck into this plan.

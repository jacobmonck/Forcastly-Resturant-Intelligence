# Forecast Engine Collapse to LightGBM — Design

**Date:** 2026-06-06
**Branch:** feat/landing-page (carry into a new branch when implementing)
**Status:** Draft — awaiting user review

## Goal

Collapse the multi-engine champion/challenger system to a single, well-tuned LightGBM quantile forecasting engine. Remove Chronos-2, remove the leaderboard, remove the per-business engine selector. Make the remaining engine measurably better than today's per-series LightGBM. Optimize for production-readiness and operator-facing simplicity over optionality.

**Why this design over the alternatives:**
- Chronos-2 zero-shot rarely beats a properly tuned LightGBM on ~90 days of tabular restaurant data with weather/holiday/promo covariates. It carries a large dependency footprint (PyTorch + transformers + ~GB model weights) without paying for itself in accuracy.
- A 3-engine × 3-bucket weekly race produces high-variance winner picks on noisy WAPE. The leaderboard suggests precision the data doesn't support.
- Operators want one model they can trust and reason about, not a leaderboard.
- Today's per-series LightGBM leaves cross-series signal on the table. A single per-business model with `series_id` as a categorical feature shares weekly patterns across menu items and gives cold-start items a usable forecast.

## Architecture

One engine: **LightGBM-quantile**. No selector. No race. No leaderboard.

```
forecast request
    │
    ▼
get_forecast_engine(business_id, db)   ← always LightGBMEngine
    │
    ▼
LightGBMEngine
    ├── trained bundle in S3?  → inference path (fast)
    └── no bundle?             → train-on-the-fly path
                                 │
                                 └── too thin?  → seasonal-naive fallback (internal)
```

`seasonal_naive` survives as the in-engine fallback inside `lightgbm_engine.py` only. It is not user-visible, not in any candidate list, has no separate code path through the API.

Chronos and the evaluator are deleted outright. The container shrinks materially: `torch`, `transformers`, `chronos-forecasting`, and their transitive deps come off the image.

Drift detection survives but compares LightGBM's live WAPE against the **seasonal-naive baseline WAPE** captured at training time. This is honest signal: "is the model still beating the simplest thing?"

## Component Changes

### Delete
- `apps/api/src/app/modules/forecasting/engine/chronos_engine.py`
- `apps/api/src/app/modules/forecasting/engine_evaluator.py`
- `apps/api/src/app/modules/forecasting/engine_selector.py` (entire file: `pick_engine_for`, `VERTICAL_DEFAULTS`, `horizon_to_bucket`, `HorizonBucket`). All call sites updated to use `get_forecast_engine` from `engine/__init__.py` directly.
- `chronos-forecasting`, `torch`, `transformers` from `apps/api/pyproject.toml`
- `chronos_device`, `chronos_model_id`, `forecast_model_cache_dir` from `apps/api/src/app/config.py`
- `forecast_engine_choices` table + model class + repository methods (Alembic drop migration)
- `is_evaluation` column on `backtest_jobs` (Alembic drop migration)
- `apps/web/src/features/forecast-engine/` (leaderboard card, pin dropdown, related types)
- Any router endpoints exposing leaderboard / engine-choice / manual-pin

### Simplify
- `engine/__init__.py`: `CANDIDATE_ENGINES` deleted. `get_forecast_engine` reduces to:
  ```python
  def get_forecast_engine(business_id=None, db=None) -> ForecastEngine:
      engine = LightGBMEngine()
      bundle = _load_bundle_if_available("lightgbm", business_id, db) if business_id and db else None
      if bundle:
          engine.load_trained_model(bundle)
      return engine
  ```
- `config.py`: `forecast_engine` setting removed (no longer pluggable).
- `forecasting/router.py`: drop leaderboard endpoints, drop manual-pin endpoint, drop engine-choice surfacing on forecast detail.
- `forecasting/service.py`: any `engine_override` plumbing used by the evaluator is removed.
- Weekly worker job that called `evaluate_business` is removed; replaced with `retrain_business_models` weekly cron (which also runs on drift trigger — single code path).

### Keep
- `engine/base.py`, `engine/features.py`, `engine/seasonal_naive.py`, `engine/output_formatter.py`, `engine/metrics.py`
- `model_registry.py`, `model_training.py` (rewrite internals), `drift.py` (rework against baseline)
- HMAC bundle signing — non-negotiable, stays
- `BacktestJob` + `BacktestService` for ad-hoc holdout testing

## LightGBM Upgrades

Today's engine: per-series quantile models (one menu item = three LGBM models). Cross-series signal ignored, ~30 row training floor per series, slow to fit N items.

### Global per-business model
One bundle per business. All series concatenated; `series_id` passed to LightGBM as a **categorical feature** (LGBM handles natively, no one-hot). Cross-item weekly patterns and holiday effects are shared. Cold-start items get a useful forecast without their own 30-row floor.

### Bundle schema v2

```python
{
  "schema_version": 2,
  "model_kind": "lightgbm",
  "model_id": "lightgbm-quantile-v2",
  "trained_at": "...",
  "training_start_date": "...",
  "training_end_date": "...",
  "feature_columns": [...],
  "categorical_features": ["series_id"],
  "series_index": {"<series_id_str>": <int_code>, ...},   # stable encoder
  "quantile_models": {0.1: <LGBM>, 0.5: <LGBM>, 0.9: <LGBM>},
  "calibration": {0.1: <iso_model>, 0.5: <iso_model>, 0.9: <iso_model>},
  "baseline_wape": <float>    # seasonal-naive holdout WAPE captured at train time
}
```

`BUNDLE_SCHEMA_VERSION` bumps 1 → 2. `_bundle_is_compatible` rejects v1 silently; the engine falls back to on-the-fly training until the worker re-trains the business on its next drift/weekly cycle. No flag-day required.

### Training pipeline (rewrite of `model_training.py`)

1. Build features on the combined frame (per-series sort, lags computed within series so they never cross series boundaries).
2. Time-based split: last 14 days = validation, prior = train.
3. Sample weighting: exponential decay over age (half-life ~60d) — recent data weighted higher.
4. Fit each quantile model with `early_stopping_rounds=50`, eval on the validation split.
5. Capture `baseline_wape` from seasonal-naive on the same validation window. Persist into the bundle for drift comparison.
6. **Baseline-reject guard:** if LightGBM val WAPE ≥ baseline_wape × 0.95 (i.e. not measurably better than naive), discard the bundle. Don't ship a model that isn't earning its weight.

### Quantile calibration
- Remove the post-hoc `min`/`max` swap at `lightgbm_engine.py:273`.
- Fit an **isotonic regression** on validation residuals per quantile so that observed coverage of `[q10, q90]` is approximately 80%. Calibration models stored in the bundle.
- After calibration, enforce `q10 ≤ q50 ≤ q90` by sorting (well-defined post-isotonic).

### Inference
- Single model loaded once per request, vectorized over all series — no per-series Python loop.
- Walk-forward iteration only when lag horizons (28d) exceed `prediction_length`; otherwise direct multi-step using future covariates.
- Unknown `series_id` at inference (item added after training) → fall back to internal seasonal-naive for that series only.

### LightGBM params (starting point, tunable later)

```python
objective="quantile", alpha=q,
n_estimators=2000, learning_rate=0.03,
num_leaves=31, min_data_in_leaf=20,
feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=5,
early_stopping_rounds=50,
categorical_feature=["series_id"],
verbose=-1,
```

### Out of scope (defer to follow-up work)
- Newsvendor / asymmetric stockout-vs-overstock loss
- Per-business hyperparameter tuning
- Conformal prediction (isotonic calibration is enough for v1)

## Schema, Migrations, UI

### Alembic migrations
1. `drop_forecast_engine_choices` — drop table, unique constraint, FKs.
2. `drop_backtest_is_evaluation` — drop `is_evaluation` column on `backtest_jobs` plus any related index/filter.
3. `trained_models.bundle_schema_version` — new int column (default 1) so v1 and v2 bundles coexist during cutover. New engine ignores v1, which triggers retrain on first use.

### Bundle compatibility cutover
- `BUNDLE_SCHEMA_VERSION` bumped 1 → 2.
- Old v1 bundles silently ignored → engine falls back to on-the-fly training for that request → worker retrains within the drift/weekly cycle.
- No coordinated cutover, no manual migration step.

### Worker jobs
- Delete: `evaluate_business_engines` cron.
- Keep + extend: `retrain_business_models` weekly cron, also runs when drift detector fires. One code path covers both triggers.

### Drift detector rework
- Compares rolling 7-day live WAPE of LightGBM to the bundle's stored `baseline_wape`.
- Trigger retrain when `live_wape > baseline_wape × 1.0` (i.e. the model is no better than naive). Threshold is per-business overridable.

### Web changes
- Delete `apps/web/src/features/forecast-engine/` and the dashboard "Engine performance" section.
- Forecast detail page: drop the `engine_choice_source` badge and any engine-name surfacing.
- Add a single **Model Health** card on the dashboard:
  - Active model name + version
  - Trained-on date and training window
  - Live WAPE (last 7d)
  - Baseline WAPE (seasonal-naive)
  - Status: `Healthy` / `Retraining queued` / `Falling back to baseline` / `Retraining failed`
- `forecasts/page.tsx:142` — hardcoded "Run Chronos-2 demand forecasts" copy → "Run demand forecasts".

### API endpoint changes
- Drop `GET /forecasting/engine-choices` and related routes.
- Add `GET /forecasting/model-health` → returns the Model Health card payload.
- Forecast detail response: drop `engine_choice_source`. Keep `model_id` for audit (bundles are HMAC-signed; the field is the audit trail).

## Testing

### New unit tests (gap-closing — current coverage is mock + formatter + metrics only)

- `test_lightgbm_train_predict.py`
  - Train on synthetic 90d × 5-series frame with a strong DOW signal → predict 14d → assert WAPE < 25% on holdout.
  - Quantile monotonicity: `q10 ≤ q50 ≤ q90` for every (series, date) row.
  - Empirical coverage of `[q10, q90]` on held-out window in [0.70, 0.90].
  - Unknown `series_id` at inference → naive fallback path returns rows, no crash.
  - Insufficient data (total rows < `MIN_TRAIN_ROWS`) → `ForecastError` raised cleanly.

- `test_features.py`
  - `lag_1`, `lag_7`, `lag_28` strictly look back (current-row target never read).
  - Rolling stats use `shift(1)` so the window ends one day before the target.

- `test_bundle_roundtrip.py`
  - Train → `serialize_bundle` → `deserialize_bundle` → predict matches pre-serialize predictions bit-for-bit.
  - Tampered MAC → `ValueError`.
  - v1 bundle bytes → rejected by `_bundle_is_compatible`, engine falls back to on-the-fly training (no crash).

- `test_drift.py`
  - Bundle `baseline_wape` vs synthetic live actuals → trigger fires when `live_wape > baseline`, not below.
  - Threshold override per business is respected.

- `test_model_training.py`
  - Baseline-reject guard: when LightGBM val WAPE ≥ baseline × 0.95, bundle is not persisted.
  - Sample weighting: recent rows weighted higher than old (assert the weight vector is monotone-decreasing in age).

- `test_router_model_health.py`
  - `GET /forecasting/model-health` returns the correct payload shape for: business with active bundle, cold-start business with no bundle, business with stale (v1) bundle.

### Removed tests
- Anything in `test_forecast_engine.py` referencing engine-selector or evaluator code paths (the mock engine itself stays as a test helper).

## Error Handling Matrix

| Scenario | Behavior |
|---|---|
| Bundle missing (cold start) | Train on the fly per request. Log INFO. |
| Bundle present, schema v1 | Treat as missing. Worker re-trains on drift/weekly cron. |
| Bundle present, HMAC fails | Refuse + log ERROR. Engine falls back to on-the-fly. Ops alert. |
| Series with `<MIN_TRAIN_ROWS` rows | LightGBM skips that series; internal seasonal-naive fills. |
| Live WAPE > baseline | Mark bundle stale, enqueue retrain, **keep serving until retrain succeeds.** A small regression is better than no forecast. |
| Retrain fails repeatedly | Continue serving the old bundle. Surface "Retraining failed" on the Model Health card. Page ops on N consecutive failures. |
| LightGBM ImportError | `ForecastError` raised at engine init. No silent fallback — the dependency must be installed. |

## Success Criteria

- Container image shrinks measurably after removing `torch` + `transformers` + Chronos weights cache.
- LightGBM test-tenant WAPE on 14-day holdout is ≤ today's per-series LightGBM WAPE (no regression), measured before and after on Golden Spoon Group and Harbor Fresh Co.
- Forecast endpoint p95 latency does not increase (single global model should match or beat per-series fan-out).
- `forecast_engine_choices` table dropped cleanly with no production read errors.
- `Model Health` card renders on dashboard with the four states above exercised on staging.

## No-Go / Revisit Signals

- After 2 weeks live: median tenant WAPE ≥ baseline × 0.9 (i.e. LightGBM is barely beating naive across the fleet) → the consolidation hasn't earned its keep. Revisit: consider reintroducing a second engine, but only with measured evidence, not the prior speculative race.

## Implementation Order (high-level)

This is the implementation outline only — the writing-plans skill produces the detailed plan after this spec is approved.

1. Tests first: write new test files against today's engine where possible, so regressions are caught during the rewrite.
2. Rewrite `LightGBMEngine` and `model_training.py` for global-model + v2 bundle + calibration + baseline-reject guard.
3. Bundle compat: bump `BUNDLE_SCHEMA_VERSION`, leave v1 rejection in `_bundle_is_compatible`.
4. Simplify `engine/__init__.py`, delete selector + evaluator + Chronos engine.
5. Drop deps from `pyproject.toml`, drop config keys.
6. Migrations: drop `forecast_engine_choices`, drop `is_evaluation`, add `bundle_schema_version`.
7. Router: drop engine-choices endpoints, add `/forecasting/model-health`.
8. Worker: delete evaluator cron, extend retrain cron + drift trigger.
9. Web: delete `forecast-engine` feature folder, ship Model Health card, fix hardcoded copy.
10. Backfill: trigger retrain on both test tenants; verify Model Health card renders all states.

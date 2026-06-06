# Restaurant Intelligence Platform — Project Handoff

**Date written:** 2026-06-04
**Authored from:** two consecutive Claude Code sessions (one compacted, one current). This document is meant to fully replace having to re-read either.
**Working dir:** `/Users/jacob/Desktop/resturant-intelligence`
**Primary user:** jacobamonck@gmail.com

---

## TL;DR — What this project is right now

A production-shaped multi-tenant restaurant forecasting + ordering platform. Backend is FastAPI + SQLAlchemy + Postgres + Redis + RQ in Docker; frontend is Next.js 15 + TanStack Query + Tailwind/shadcn. Two test tenants are seeded.

Forecasting has gone from a single zero-shot Chronos-2 path to a **champion/challenger system** that races three engines (Chronos-2, LightGBM, seasonal-naive) per business per horizon and stores the winner, and a **per-business model persistence layer** (LightGBM bundles persisted to SeaweedFS, drift-triggered retraining). Everything is wired end-to-end and verified against the **Golden Spoon Group** test tenant.

There is no UI for tenant authentication yet — the system is pre-auth/internal. Multi-tenancy is enforced at the data layer (every business-scoped query filters by `business_id`).

---

## Quick orientation: where things live

```
apps/
├── api/                              # FastAPI backend
│   ├── alembic/versions/             # 3 migrations to date
│   ├── pyproject.toml                # deps: chronos-forecasting, lightgbm, boto3, etc.
│   ├── scripts/generate_sample_data.py  # the *fixed* seeder (don't trust the original)
│   └── src/app/
│       ├── config.py                 # All settings (FORECAST_ENGINE, S3_*, etc.)
│       ├── database.py
│       ├── shared/                   # ids, pagination, security, object_storage (NEW)
│       ├── modules/                  # vertical-sliced domains
│       │   ├── businesses/           # has `vertical` field (NEW)
│       │   ├── locations/
│       │   ├── items/
│       │   ├── recipes/
│       │   ├── inventory/
│       │   ├── suppliers/
│       │   ├── ordering/
│       │   ├── pos_integrations/
│       │   ├── weather/              # OpenMeteo + Calendar
│       │   ├── email/                # Resend
│       │   ├── notifications/
│       │   ├── jobs/                 # queue.py = RQ enqueue helpers
│       │   ├── dashboard/            # summary aggregator
│       │   └── forecasting/
│       │       ├── models.py         # ForecastJob, BacktestJob, ForecastEngineChoice, TrainedModel (NEW)
│       │       ├── repository.py
│       │       ├── service.py        # ForecastService, BacktestService (engine-aware)
│       │       ├── router.py         # /forecast-jobs, /backtest-jobs, /forecast-engine/*, /models/* (NEW)
│       │       ├── schemas.py
│       │       ├── dataframe_builder.py
│       │       ├── engine/           # base, chronos, lightgbm, seasonal_naive, mock
│       │       ├── engine_selector.py    # vertical defaults + pick_engine_for()
│       │       ├── engine_evaluator.py   # rolling-backtest champion/challenger
│       │       ├── model_registry.py     # NEW — Trained-model CRUD + bytes
│       │       ├── model_training.py     # NEW — 2-stage LightGBM training
│       │       └── drift.py              # NEW — rolling WAPE check
│       └── workers/
│           ├── worker.py             # rq worker --with-scheduler
│           ├── scheduler.py          # bootstrap_schedule() registers recurring jobs
│           └── tasks/
│               ├── forecast_tasks.py
│               ├── engine_eval_tasks.py
│               ├── model_training_tasks.py   # NEW
│               ├── scheduled_tasks.py        # weekly_engine_evaluation, daily_drift_check (NEW)
│               ├── weather_tasks.py, pos_sync_tasks.py, email_tasks.py
└── web/                              # Next.js 15 dashboard
    ├── pnpm-lock.yaml, package.json
    └── src/
        ├── types/api.ts              # hand-written domain types
        ├── lib/api/                  # client + query-keys + errors
        ├── features/                 # api+hooks+components per domain
        │   ├── businesses/, forecasts/, backtests/, recipes/, inventory/, …
        │   ├── forecast-engine/      # NEW — leaderboard card
        │   └── trained-models/       # NEW — registry card
        ├── components/               # ui/, tables/, charts/, layout/, etc.
        └── app/(dashboard)/          # routes
docker-compose.yml                    # postgres, redis, seaweedfs (NEW), api, worker, migrate, web
```

---

## System architecture (one screen)

- **Multi-tenancy:** Every business-scoped resource has `business_id` and is filtered on every query. There's no auth UI yet but the data model is ready for it (Memberships exist).
- **Forecasting engines:** Three engines all implement `ForecastEngine` ABC:
  - `ChronosEngine` — `amazon/chronos-2` foundation model, zero-shot, transformer
  - `LightGBMEngine` — per-series quantile gradient boosting (now supports persisted bundles)
  - `SeasonalNaiveEngine` — last-4-same-DOW mean baseline
  - `MockForecastEngine` — test-only
- **Engine selection (champion/challenger):**
  - `engine_selector.pick_engine_for(business_id, horizon_days, db)` looks up `forecast_engine_choices` → vertical default → global default
  - `engine_evaluator.evaluate_business()` races all candidates against the last 7/14/21d for each horizon bucket and writes the winner
  - Manual trigger: `POST /businesses/{id}/forecast-engine/evaluate`
  - Weekly auto-trigger: `weekly_engine_evaluation` scheduled task (Sundays-ish, self-reschedules 7 days out)
- **Model persistence (per-business fine-tuning):**
  - `trained_models` table tracks one active row per (business, model_kind)
  - Bytes live in SeaweedFS at `s3://restaurant-models/{model_kind}/{business_id}/{id}.{ext}`
  - `LightGBMEngine.train(context_df)` → serializable bundle; `LightGBMEngine.load_trained_model(bundle)` swaps in pre-fit per-series models
  - Engine factory automatically loads the active bundle when called with `business_id` + `db`
  - **NOT used for backtests** (would leak through the holdout window)
- **Drift detection:**
  - Daily `daily_drift_check` task computes rolling 14-day WAPE per business
  - Triggers retrain when `recent_wape > baseline_wape * 1.20`
- **Background jobs:** RQ on Redis. Worker = `rq worker --with-scheduler`. Periodic tasks self-reschedule.
- **Object storage:** SeaweedFS S3 gateway in dev (port 8333). Drop-in for real AWS S3 in prod (set `S3_ENDPOINT_URL=""`).
- **Weather:** OpenMeteoWeatherProvider (real provider; calls live API).
- **Email:** Resend in prod, fake provider in tests (`EMAIL_PROVIDER=fake`).
- **POS:** Square integration scaffolded; not exercised end-to-end.

---

## Test data + access

| Item | Value |
|---|---|
| API base | `http://localhost:8000/api/v1` |
| API docs | `http://localhost:8000/docs` |
| Web dashboard | `http://localhost:3000` |
| Postgres | `localhost:5432`, user/pass `restaurant`/`restaurant`, db `restaurant_intelligence` |
| Redis | `localhost:6379/0` |
| SeaweedFS S3 | `http://localhost:8333` (access key `seaweed-dev-access`, secret `seaweed-dev-secret`, bucket `restaurant-models`) |
| SeaweedFS master | `http://localhost:9333` |
| SeaweedFS filer | `http://localhost:8888` |

**Tenants (created via `scripts/generate_sample_data.py`):**
- **Golden Spoon Group** (`8f65bec1-b604-47fb-9355-5339503ab689`, slug `golden-spoon`, vertical=`casual`) — primary test tenant, has the active LightGBM model + leaderboard data
- **Harbor Fresh Co** (`0ec91a97-376c-4229-b601-ea1aa11f985b`, slug `harbor-fresh`) — secondary

Each tenant has ~12 forecastable series, ~5 months of seeded daily sales with stable per-item base_units, DOW multipliers `[0.85, 0.95, 1.00, 1.05, 1.20, 1.40, 1.30]`, and a "rainy days = 0.85x" rule. The seed is **deterministic** for accuracy testing.

---

## Detailed log of what's been built

### Phase 0 — Bootstrap (compacted session)

The entire spec from the system prompt was implemented end-to-end: SQLAlchemy models, Alembic, Docker Compose, all CRUD domains (businesses, locations, items, recipes, ingredients, inventory, suppliers, order_recommendations, supplier_orders), weather/calendar covariates, sales bulk-upsert, real ChronosEngine pipeline, ordering engine, Resend email provider, Square POS scaffolding, notifications, audit logs, dashboard summary, sample data scripts, smoke tests. **No mocks in production paths** — `FORECAST_ENGINE=test_mock` swaps in mocks only when explicitly requested.

### Phase 1 — Frontend dashboard (compacted session)

Full Next.js 15 app under `apps/web/`. Per-feature modules under `src/features/{domain}/{api,hooks,*.tsx}`. All routes under `src/app/(dashboard)/`. Stack:
- TanStack Query for data fetching
- TanStack Table for tables (with `any` for heterogeneous TValue — known issue with strict generics)
- shadcn/ui + Tailwind for components
- React Hook Form + Zod for forms
- Zustand for active-business switcher (persisted to localStorage)
- Sonner for toasts
- Recharts for forecast / backtest charts

Notable design decisions:
- Hand-written `types/api.ts` rather than only generated OpenAPI types — generated is the source of truth for URLs, hand-written for UI shapes
- All query keys factored through `lib/api/query-keys.ts`
- Active-business switcher in top bar; `useActiveBusinessId()` hook is the standard way to scope a page

### Phase 2 — Bugs found and fixed during dogfooding

| Issue | Root cause | Fix |
|---|---|---|
| Ordering tab 500s | `Mapped[list]` (untyped) + `lazy="noload"` made Pydantic see scalars | Typed as `Mapped[list["SupplierOrder"]]`, removed `lazy="noload"` |
| Recommendation page 404 | Business switcher held stale localStorage ID after smoke-test deletion | Auto-recovery in switcher: if the stored ID 404s, fall back to first available |
| Forecast results "network error" | Page-size 1000 exceeded `PaginationParams` cap of 500 | Raised cap to 1000 |
| Supplier order "View" → 404 | Link routed to `recommendations/{supplier_order_id}` (wrong ID) | Added `recommendation_id` to `SupplierOrderOut`, fixed link |
| Forecast accuracy was a flat line | **The seed data was broken**: `base_sales = random.uniform(15, 60)` was inside the per-day loop, so every day each item had a different random base | Stable per-item `base_units`, DOW multipliers, weather rule. This was the actual root cause of "the model is bad" — Chronos was correctly modeling noise |
| WAPE displayed as 3,416% | `compute_wape` returned `* 100`, UI also multiplied | Returned fraction; UI multiplies once |
| Docker `migrate` rejected `Literal["lightgbm"]` | Each compose service builds its own image despite shared context | `docker compose build api worker migrate` (all three) |
| LightGBM ImportError in container | `uv.lock` wasn't regenerated | `uv lock` before rebuild |
| Docker daemon got wedged (500/502s) | Docker Desktop was glitchy | Restart Docker Desktop |

### Phase 3 — Champion/challenger engine selection (compacted session + this session)

**Backend (compacted):**

- New `ForecastEngineChoice` model + migration. PK on `id`, unique constraint on `(business_id, horizon_bucket)`.
- `engine_selector.py` with `VERTICAL_DEFAULTS` (coffee/smoothie/qsr/bakery/fine_dining/casual/other) and `pick_engine_for(business_id, horizon_days, db)` that does:
  1. Look up `forecast_engine_choices` for (business, horizon_bucket)
  2. Fall back to vertical default
  3. Fall back to `settings.forecast_engine`
- `SeasonalNaiveEngine` (third candidate, last-4-same-DOW mean)
- `engine_evaluator.evaluate_business(business_id, db)` runs `CANDIDATE_ENGINES × {7d, 14d, 21d}` holdouts inline, picks lowest WAPE per bucket, upserts to `forecast_engine_choices`
- `engine_eval_tasks.run_engine_evaluation` worker entrypoint + `enqueue_engine_evaluation` helper
- `weekly_engine_evaluation` scheduled task at 04:00 UTC that self-reschedules `~7 days out` (hack: `_next_run_at(4,0) + timedelta(days=6)` because the bootstrap only knows daily slots)
- New endpoints:
  - `POST /businesses/{id}/forecast-engine/evaluate` (queues evaluation)
  - `GET /businesses/{id}/forecast-engine/leaderboard`
- `engine` field on `ForecastJob` and `BacktestJob` (captured at creation time, survives global default flips)
- `is_evaluation` field on `BacktestJob`; default backtest list filters `is_evaluation=False` with `?include_evaluation=true` override
- `vertical` field on `Business`
- `BacktestService.create_job` accepts `engine_override` and `is_evaluation` kwargs for evaluator use
- `_execute_backtest` deliberately does **not** pass `business_id`/`db` to the engine factory — otherwise persisted LightGBM bundles would leak through the holdout window

**Frontend (this session):**

- `types/api.ts` — `engine` on `ForecastJob`/`BacktestJob`, `vertical` on `Business`, `is_evaluation` on `BacktestJob`, new `ForecastEngineChoice` + `EngineEvaluationTrigger` types
- New `features/forecast-engine/` module:
  - `api.ts` — leaderboard GET + evaluate POST
  - `hooks.ts` — `useForecastEngineLeaderboard`, `useTriggerEngineEvaluation` (invalidates leaderboard + backtest-jobs)
  - `leaderboard-card.tsx` — 3-column bucket view (short/medium/long) with winner badge, source tag ("Rolling backtest" / "Vertical default" / "Global default"), per-candidate WAPE+MAE ranked table, last-evaluated relative time, and **Re-evaluate** button
- Leaderboard card sits above the jobs table on `/forecasts`
- `/forecasts` and `/backtests` tables gained Engine columns
- Forecast detail page: metadata grid now has Engine stat (5-col grid)
- Backtest detail page: metadata line shows Engine + Model + Holdout + "Evaluator run" badge when `is_evaluation=true`
- Hardcoded "Chronos-2" copy removed from page descriptions and "Polling for completion…" alert text
- Businesses create dialog: new Vertical select (7 options); table gained Vertical column with humanized badge

**Verified live for Golden Spoon (casual vertical):**
- Evaluation runs 9 inline backtests cleanly
- Chronos won every bucket: short 5.6% / medium 7.6% / long 6.6% WAPE
- Default backtest list = 5 user rows; `?include_evaluation=true` = 14 (the 9 hidden evaluator runs are tagged)
- New forecasts pick up the right engine; flipping a choice row to lightgbm changes the next forecast's `engine` field

### Phase 4 — Model persistence + per-business fine-tuning (this session)

**Storage:**
- `seaweedfs` docker-compose service (chrislusf/seaweedfs:latest, `weed server -s3 -dir=/data`). Ports 9333/8333/8888. Persisted via `seaweedfs_data` volume.
- Healthcheck initially failed because container `localhost` resolves to IPv6 (`::1`) which the server doesn't bind. Fixed by using explicit `127.0.0.1` and pointing at master endpoint `/cluster/status` (S3 endpoint returns 403 on `GET /` which trips `wget --spider`).
- `boto3>=1.35.0` added to deps; `uv.lock` regenerated
- `app/shared/object_storage.py` — process-cached boto3 client, bucket auto-create, race-tolerant get/put with retries, drop-in for real AWS S3

**Registry:**
- `trained_models` table: `id, business_id, model_kind, version, storage_uri, training_start_date, training_end_date, trained_at, baseline_wape, metrics_json, is_active`. Indexed on `(business_id)`, `(is_active)`, `(model_kind)`.
- Migration `ffe02b6c88c6_trained_models.py`. **Hand-written** because the autogenerate ran inside `--rm` container so the file vanished (the migrate service doesn't bind-mount the alembic dir).
- `app/modules/forecasting/model_registry.py`:
  - `get_active_model(business_id, model_kind, db)`
  - `load_active_bundle(business_id, model_kind, db)` — non-fatal on S3 errors (returns None, caller falls back)
  - `register_new_version(...)` — atomic-ish: upload bytes first, then deactivate prior rows, then insert new active row, then commit
  - `list_for_business(business_id, db)`
  - Storage key schema: `{model_kind}/{business_id}/{model_id}.{ext}` — same UUID as the registry row id, so bytes and metadata can never get out of sync

**LightGBM refactor:**
- `LightGBMEngine` constructor now accepts `trained_bundle: dict | None`
- `train(context_df)` returns a serializable bundle dict (per-series `{0.1: LGBMRegressor, 0.5: ..., 0.9: ...}`)
- `load_trained_model(bundle)` swaps it in
- `predict()` uses bundle when loaded; falls back to on-the-fly training per series otherwise
- New series (added after training) get the on-the-fly fallback automatically
- Bundle format includes `schema_version` (=1); incompatible versions silently ignored
- `serialize_bundle(bundle) -> bytes` / `deserialize_bundle(bytes) -> dict` using joblib (good compression for tree ensembles)
- Bundle size: 5.6MB for Golden Spoon (12 series × 3 quantiles)

**Engine factory wiring:**
- `get_forecast_engine(name=None, *, business_id=None, db=None)` — new keyword args
- LightGBM path auto-loads the active bundle when `business_id`+`db` are provided
- Failures log a warning and return the engine without a bundle (graceful degradation)
- **Forecast worker** passes them; **backtest worker** deliberately does NOT (would leak)

**Training pipeline:**
- `model_training.train_lightgbm_for_business(business_id, db)`:
  1. **Stage 1:** train on data through `today - 14d`, predict the 14-day holdout, compute overall WAPE → this becomes `baseline_wape`
  2. **Stage 2:** retrain on full history (no holdout) and persist that bundle (so production uses the most up-to-date model)
- `model_training_tasks.train_business_model(business_id, model_kind)` worker entrypoint
- `enqueue_model_training(business_id, model_kind)` helper in `jobs/queue.py`

**Drift detection:**
- `app/modules/forecasting/drift.py`:
  - `compute_recent_wape(business_id, db)` — joins last 14d ForecastResults with actuals, dedupes (loc, item, date), computes WAPE if ≥20 pairs
  - `check_and_enqueue_retrains(db)` — for each active TrainedModel: if `recent > baseline * 1.20`, enqueue retrain
- `daily_drift_check` scheduled task at 05:00 UTC (after the 03:00 daily POS sync so yesterday's actuals are present)

**API endpoints:**
- `POST /businesses/{id}/models/retrain` — body `{"model_kind": "lightgbm"}`, queues training, returns 202
- `GET /businesses/{id}/models` — registry rows newest first

**Frontend:**
- `types/api.ts` — `TrainedModel` and `ModelTrainingTrigger` types
- `features/trained-models/` module:
  - `api.ts` — list + retrain
  - `hooks.ts` — `useTrainedModels` (10s polling so a new version appears after retrain without manual refresh), `useTriggerRetrain`
  - `registry-card.tsx` — active model row (kind badge, baseline WAPE, training window, storage path), collapsible "Previous versions" `<details>`, **Retrain LightGBM** button
- Card sits below the leaderboard card on `/forecasts`

**Verified live for Golden Spoon:**
- Retrain queued via POST → worker trained 12 series, baseline_wape=9.58%, bundle bytes=5,649,030
- Bundle uploaded to `s3://restaurant-models/lightgbm/8f65bec1-b604-47fb-9355-5339503ab689/77bff97a-30c0-41a4-9f13-02b554ed07da.joblib`
- `GET /models` returns the row with full holdout metrics
- Forced `chosen_engine=lightgbm` in `forecast_engine_choices` for short bucket → new forecast had `engine: lightgbm` and completed cleanly with the persisted bundle

---

## What didn't work / had to debug

| Symptom | Diagnosis | Resolution |
|---|---|---|
| `error getting credentials - err: exec: "docker-credential-desktop": executable file not found in $PATH` | macOS Docker Desktop's credential helper isn't on shell PATH | Prepend Docker.app bin: `PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose build ...` — every Bash invocation to docker uses this prefix |
| SeaweedFS healthcheck stayed unhealthy | Inside container, `localhost` resolves to `::1` (IPv6) which SeaweedFS doesn't bind; also S3 endpoint returns 403 on unauthenticated GET / | Healthcheck uses `wget --spider http://127.0.0.1:9333/cluster/status` (explicit IPv4, master endpoint always returns JSON) |
| `migrate` service couldn't start with new healthcheck-dependent compose | seaweedfs blocked it during initial up | Fixed healthcheck first |
| Alembic autogenerate inside `docker compose run --rm migrate` produced a file inside the container that was deleted with `--rm` | The migrate service has no bind mount on `alembic/versions/` | **Workaround in use:** hand-write the migration based on autogenerate logs. Long-term fix: bind-mount `./apps/api/alembic` into the migrate service. |
| Initial LightGBM (8.0% WAPE) lost to Chronos (6.8%) | Expected outcome — the data wasn't sparse/weekly enough for LightGBM to dominate. Confirmed Chronos-2 is the right default. | Kept both engines; champion/challenger picks per-business automatically |
| Forecast was flat ~500 line on the chart | Seed was generating random base_sales **inside** the per-day loop | Rewrote `generate_sample_data.py` with stable per-item base_units + DOW multipliers + weather rule. Re-seeded with `--reseed` flag (also added) |
| Chronos model ID `amazon/chronos-2-tiny` 404 on HuggingFace | There is no "tiny" variant — Chronos-2 is one model | `CHRONOS_MODEL_ID=amazon/chronos-2` |
| Chronos `predict_df()` arg errors | chronos-forecasting 2.2.2 uses `id_column`/`timestamp_column`/`target`/`future_df` not `id_col`/etc. and expects columns named `item_id`/`timestamp`/`target` | Renamed columns and args in `chronos_engine.py` |
| `Mapped[list]` (untyped) + `lazy="noload"` caused Pydantic to deserialize as scalars → 500s on ordering tab | Both fixes required | Typed as `Mapped[list["X"]]`, removed `lazy="noload"` (kept where Pydantic serialization isn't needed) |
| `BusinessSwitcher` 404 spiral | Stale `business_id` in localStorage pointed at a deleted smoke-test tenant | Switcher now catches the 404 and auto-recovers to the first available business |
| Hot reload on web container required separate dev mode | Production-build Next.js doesn't hot-reload | Switched compose web service to `target: deps` + bind mount `./apps/web:/app` + anonymous volumes for `node_modules` and `.next` |

---

## Ideas explored but not implemented

These were discussed in the "end-all be-all" architecture conversation and are documented here so the next chat can pick up the thread.

**Tier 2 — Global model with cross-tenant learning.** Train one big model (LightGBM with categorical embeddings, or TFT, or PatchTST) on the union of all businesses' data, with `business_id` and `vertical` as features. Cross-tenant learning helps new tenants on day 1. Requires real MLOps (feature store, training pipeline, model registry, monitoring). Tenant-isolation question for enterprise customers. **Deferred until ≥10 tenants exist.**

**Tier 3 — Chronos LoRA fine-tunes per business.** Highest accuracy ceiling but needs GPU, ~3–6 weeks of pipeline work. The current persistence layer is **scaffolded for this**:
- `model_kind` field accepts `"chronos_lora"` (only `"lightgbm"` is implemented today)
- `_EXTENSION_BY_KIND` and `_deserialize_for_kind` in `model_registry.py` have one-line stubs to add
- S3 layout `{model_kind}/{business_id}/{id}.{ext}` already accommodates multi-file LoRA adapters (would unpack a tarball)
- `get_forecast_engine` already accepts `business_id`+`db`; only the bundle interpreter changes
- **Skip until LightGBM is proven insufficient.** The honest take is that richer covariates and decision-aware loss give 15–30% accuracy lift, model architecture only 2–5%.

**Tier 4 — Decision-aware (newsvendor) loss.** Train models to minimize **expected ordering cost** (overstock $X/unit vs stockout $Y/unit are rarely equal) rather than MSE. Almost always beats accuracy-tuned models on the metric the user actually feels. Would replace the LightGBM `objective="quantile"` with a custom asymmetric loss. **This is probably the highest-ROI ML improvement after covariates.**

**Tier 5 — Causal + closed-loop.** "What will demand be if I run this promotion?" rather than "what will demand be?" Bayesian causal models, the system's own ordering decisions feed back as treatments. Research-grade. Walmart and Amazon do this internally.

**Other proposals discussed:**
- **Continuous online learning** (Bayesian / state-space). Hard to operationalize, can be unstable.
- **Hierarchical/reconciled forecasts** (MinT) — forecast at multiple levels (item × location × day) and reconcile.
- **Richer covariates** (promotions, prices, events, foot traffic, Google Trends). My recommendation was: do this BEFORE fancier models. Not implemented because the data sources aren't there yet.
- **MinIO** as the object storage backend — user vetoed in favor of SeaweedFS (also S3-compatible, so the boto3 code is identical).

---

## Outstanding bugs / gaps / known limitations

- **No auth UI.** Tenants are isolated at the DB layer but anyone with API access sees all businesses. `lib/auth/` exists but isn't enforced.
- **POS sync** (Square) is scaffolded but not exercised end-to-end. The provider abstraction is in place.
- **Email sending** uses Resend but I haven't validated against a live account. The fake provider works in tests.
- **The leaderboard UI shows the chosen engine and source**, but there's no way for a user to **manually override** a choice from the UI. Today you must `UPDATE forecast_engine_choices ...` in SQL.
- **The backtest detail page** shows the engine and an "Evaluator run" badge, but doesn't surface *why* the engine was chosen for a given forecast (the "source" tag from the leaderboard isn't joined onto forecast detail).
- **Migrate service has no bind-mount on `alembic/versions/`** so autogenerated migrations vanish when the container exits. Workaround: hand-write the migration from autogenerate logs. Long-term fix would be one line in docker-compose:
  ```yaml
  migrate:
    volumes:
      - ./apps/api/alembic:/app/alembic
  ```
- **The default `forecast_engine` setting in config.py** is still `chronos`. The champion/challenger will override per-business but newly-created businesses without a vertical will hit this default.
- **Drift detector requires ≥20 (actual, predicted) pairs** in the last 14 days — businesses with very few forecast runs won't trigger drift retrains.
- **Drift threshold is hardcoded at 1.20 (20% degradation).** No per-business override.
- **No promotions/events covariates yet.** The covariate plumbing supports them (`promotion_active`, `discount_pct` in `COVARIATE_FEATURE_COLUMNS`) but nothing populates them.
- **`scripts/generate_sample_data.py` was hand-fixed** but I haven't validated its `--reseed` flag from scratch in this session.
- **Tests:** the codebase has a `tests/` directory but I haven't run pytest against the new modules (`model_registry.py`, `model_training.py`, `drift.py`, `engine_evaluator.py`). Expect to need to add fixtures for `S3_ENDPOINT_URL` and stub `boto3` for unit tests.
- **The `cleanup` of old `trained_models` bytes from SeaweedFS** isn't implemented. Old inactive registry rows still point at real bytes — eventually we should delete the bytes for rows older than N versions. The `delete_key` helper exists in `object_storage.py` but isn't wired.
- **Web server-side rendering** of the dashboard pages is just `"use client"` everywhere. No real SSR or streaming.

---

## Suggested next steps (in priority order)

1. **Production-quality bind mount for migrate** so autogenerate works on the host (1-line compose fix).
2. **Add a "Manual override" UI** on the leaderboard card so users can pin an engine for a horizon bucket without SQL. Backend: add `source="manual"` writes via `POST /forecast-engine/choice`.
3. **Promotion / event covariates.** Add a `promotions` table and a CSV importer. The forecasting pipeline already accepts `promotion_active`/`discount_pct` columns. This is the highest-leverage accuracy improvement available right now.
4. **Auth.** Build an actual login flow with Memberships gating tenant access. Currently the API is open.
5. **Drift threshold per business** (or per vertical) — coffee shops are noisier than fine dining.
6. **Surface the engine choice's source/reason on the forecast detail page** — closes the loop so the user can see "this forecast used LightGBM because the rolling backtest picked it last week, baseline_wape=5.6%."
7. **Newsvendor-style loss** on LightGBM. Could be a third quantile triple optimized for asymmetric stockout vs overstock costs. Big ROI.
8. **Cleanup task for old trained_models bytes** — drop S3 objects for inactive rows older than N versions.
9. **CI: run pytest, ruff, mypy on every change.** There's nothing automated today.
10. **Tier 2 global model** when you have ≥10 tenants.
11. **Chronos LoRA** when you have GPU budget AND can prove LightGBM is the bottleneck.

---

## Operational gotchas (read before you touch Docker)

- **Always prepend** `PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"` to any `docker compose ...` command, or you'll get the credential helper error on macOS.
- **`docker compose build api worker migrate`** — all three. They share `context: ./apps/api` but each rebuilds independently. Forgetting `migrate` is the #1 source of "the new field isn't in the database."
- **Rebuild after**:
  - Any change to `apps/api/src/app/**`
  - Any change to `apps/api/pyproject.toml` (also re-run `uv lock` first inside `apps/api/`)
  - Any new alembic migration file (migrate image bakes the alembic dir at build time)
- **Restart api/worker after rebuild** with `docker compose up -d --force-recreate api worker`.
- **Web container hot-reloads automatically** via bind mount — don't rebuild it for code changes.
- **`migrate` ran with `--rm` deletes container files** — autogenerated migrations vanish unless you bind-mount `alembic/`.
- **SeaweedFS healthcheck wants `127.0.0.1`** not `localhost` — DO NOT "fix" this back to `localhost`.
- **Backtest engine factory call must NOT pass `business_id`+`db`** — that would load the persisted bundle, which was trained on data that includes the holdout window. The comment in `_execute_backtest` explains.
- **uv.lock must be regenerated** (`cd apps/api && uv lock`) when adding any Python dep, before building the image. Otherwise the new package isn't in the image even after rebuild.

---

## Key file index (full paths from repo root)

**Backend forecasting (the part that changed the most):**
- `apps/api/src/app/modules/forecasting/models.py`
- `apps/api/src/app/modules/forecasting/repository.py`
- `apps/api/src/app/modules/forecasting/service.py`
- `apps/api/src/app/modules/forecasting/router.py`
- `apps/api/src/app/modules/forecasting/schemas.py`
- `apps/api/src/app/modules/forecasting/dataframe_builder.py`
- `apps/api/src/app/modules/forecasting/engine/__init__.py` ← engine factory
- `apps/api/src/app/modules/forecasting/engine/base.py`
- `apps/api/src/app/modules/forecasting/engine/chronos_engine.py`
- `apps/api/src/app/modules/forecasting/engine/lightgbm_engine.py` ← refactored for persistence
- `apps/api/src/app/modules/forecasting/engine/seasonal_naive.py`
- `apps/api/src/app/modules/forecasting/engine/mock_engine.py`
- `apps/api/src/app/modules/forecasting/engine/features.py`
- `apps/api/src/app/modules/forecasting/engine/metrics.py`
- `apps/api/src/app/modules/forecasting/engine/output_formatter.py`
- `apps/api/src/app/modules/forecasting/engine_selector.py`
- `apps/api/src/app/modules/forecasting/engine_evaluator.py`
- `apps/api/src/app/modules/forecasting/model_registry.py` ← NEW
- `apps/api/src/app/modules/forecasting/model_training.py` ← NEW
- `apps/api/src/app/modules/forecasting/drift.py` ← NEW

**Backend workers:**
- `apps/api/src/app/workers/scheduler.py`
- `apps/api/src/app/workers/tasks/forecast_tasks.py`
- `apps/api/src/app/workers/tasks/engine_eval_tasks.py`
- `apps/api/src/app/workers/tasks/model_training_tasks.py` ← NEW
- `apps/api/src/app/workers/tasks/scheduled_tasks.py`
- `apps/api/src/app/workers/tasks/weather_tasks.py`
- `apps/api/src/app/workers/tasks/pos_sync_tasks.py`
- `apps/api/src/app/workers/tasks/email_tasks.py`

**Backend shared:**
- `apps/api/src/app/shared/object_storage.py` ← NEW
- `apps/api/src/app/config.py`
- `apps/api/src/app/modules/jobs/queue.py`

**Backend businesses (now with vertical):**
- `apps/api/src/app/modules/businesses/models.py`
- `apps/api/src/app/modules/businesses/schemas.py`
- `apps/api/src/app/modules/businesses/service.py`

**Migrations (in order):**
- `apps/api/alembic/versions/5835ad1c1bdb_initial.py`
- `apps/api/alembic/versions/a74fa60a1b94_engine_selection.py` — adds `engine` to jobs, `is_evaluation` to backtest_jobs, `vertical` to businesses, `forecast_engine_choices` table
- `apps/api/alembic/versions/ffe02b6c88c6_trained_models.py` ← NEW

**Frontend (this session changes):**
- `apps/web/src/types/api.ts`
- `apps/web/src/lib/api/query-keys.ts`
- `apps/web/src/features/forecast-engine/{api,hooks,leaderboard-card}.ts(x)` ← NEW
- `apps/web/src/features/trained-models/{api,hooks,registry-card}.ts(x)` ← NEW
- `apps/web/src/app/(dashboard)/forecasts/page.tsx`
- `apps/web/src/app/(dashboard)/forecasts/jobs/[forecastJobId]/page.tsx`
- `apps/web/src/app/(dashboard)/backtests/page.tsx`
- `apps/web/src/app/(dashboard)/backtests/jobs/[backtestJobId]/page.tsx`
- `apps/web/src/app/(dashboard)/businesses/page.tsx`

**Infrastructure:**
- `docker-compose.yml`
- `apps/api/pyproject.toml`
- `apps/api/uv.lock`

---

## Verification recipes (paste-ready)

**Stack up:**
```bash
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose up -d
```

**Apply migrations after a rebuild:**
```bash
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose build migrate
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose run --rm migrate
```

**Rebuild + restart api/worker after backend code change:**
```bash
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose build api worker
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose up -d --force-recreate api worker
```

**Trigger engine evaluation:**
```bash
curl -X POST http://localhost:8000/api/v1/businesses/8f65bec1-b604-47fb-9355-5339503ab689/forecast-engine/evaluate
```

**View leaderboard:**
```bash
curl -s http://localhost:8000/api/v1/businesses/8f65bec1-b604-47fb-9355-5339503ab689/forecast-engine/leaderboard | python3 -m json.tool
```

**Trigger LightGBM retrain:**
```bash
curl -X POST http://localhost:8000/api/v1/businesses/8f65bec1-b604-47fb-9355-5339503ab689/models/retrain \
  -H "Content-Type: application/json" -d '{"model_kind":"lightgbm"}'
```

**List trained models:**
```bash
curl -s http://localhost:8000/api/v1/businesses/8f65bec1-b604-47fb-9355-5339503ab689/models | python3 -m json.tool
```

**Inspect SeaweedFS bucket from boto3:**
```bash
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose exec -T api /app/.venv/bin/python -c "
from app.shared.object_storage import get_s3_client
s3 = get_s3_client()
for obj in s3.list_objects_v2(Bucket='restaurant-models').get('Contents', []):
    print(obj['Key'], obj['Size'], 'bytes')
"
```

**Drop into Postgres:**
```bash
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose exec -T postgres bash -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT * FROM trained_models;"'
```

**Watch worker logs:**
```bash
PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH" docker compose logs -f worker
```

**Force a specific engine for a horizon bucket (temporary manual override):**
```sql
UPDATE forecast_engine_choices
   SET chosen_engine='lightgbm', source='manual'
 WHERE business_id='8f65bec1-b604-47fb-9355-5339503ab689'
   AND horizon_bucket='short';
```

**Frontend typecheck + lint:**
```bash
cd apps/web && pnpm typecheck && pnpm lint
```

---

## User preferences observed (continuation hints)

These came up across both sessions and tend to recur:

- Prefers **terse status updates** over running commentary; one sentence per meaningful event is plenty.
- **Likes architectural walk-throughs with tradeoffs** before implementing big things (used this pattern for both the champion/challenger and the model persistence work).
- **Will pick the comprehensive option** when offered ("Both — start with LightGBM, scaffold for LoRA later").
- **Prefers manual + automated triggers together** for control surfaces (manual retrain button + drift-triggered retrain; manual evaluate button + weekly schedule).
- Used **SeaweedFS instead of MinIO** when offered MinIO as a default — note this preference for any future object-storage decisions.
- Authorized destructive ops as needed: deleting smoke-test business, recreating containers, re-seeding businesses. Has not given carte blanche.
- Wants the platform to feel **production-ready**, not a demo.

---

## Glossary of terms used in this codebase

- **Series** — `(business_id, location_id, item_id)` triple. The forecasting unit. `series_id` is rendered as `"{biz}__{loc}__{item}"`.
- **Horizon** — number of days to forecast forward.
- **Horizon bucket** — `short` (≤7d), `medium` (8–14d), `long` (15–30d). Used by champion/challenger so we don't pick the same engine for a daily and a monthly forecast.
- **Engine** — the implementation of `ForecastEngine` ABC. Currently chronos / lightgbm / seasonal_naive / test_mock.
- **Champion/challenger** — the rolling-backtest system that races engines and picks a winner per business per horizon bucket.
- **Bundle** — a serializable dict containing per-series LightGBM models. The persisted unit in SeaweedFS.
- **TrainedModel** — a registry row pointing at a bundle. One per (business, model_kind) is `is_active`.
- **Cold-start vertical default** — the engine pick used for a business before enough data exists for the rolling backtest to produce a winner.
- **Baseline WAPE** — the holdout WAPE recorded at training time. Drift detector compares recent rolling WAPE against this.
- **Holdout** — the last N days of data withheld from training, used to score the model.
- **Evaluator run** — a `BacktestJob` row with `is_evaluation=True`, created internally by `engine_evaluator`. Hidden from the user-facing list by default.

---

**End of handoff. New chat: read this top-to-bottom and you have everything.**

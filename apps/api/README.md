# Restaurant Intelligence API

A production-ready multi-tenant restaurant forecasting and ordering intelligence platform.

## Product Purpose

This platform helps restaurants forecast item-level demand, evaluate forecast accuracy, plan inventory, and generate supplier order recommendations. It uses operational data (POS sales), weather, calendar, holiday, event, and promotion signals to forecast demand and convert forecasted demand into recommended supplier orders.

## Architecture

**Modular monolith**: single FastAPI application with PostgreSQL, Redis, and one or more worker processes. Modules are organized for future extraction into microservices.

```
API Process     → FastAPI + SQLAlchemy + PostgreSQL
Worker Process  → RQ workers + Redis + same DB
Background Jobs → Forecast, Weather sync, POS sync, Email delivery
```

## Forecasting System

The forecasting pipeline uses **Chronos-2** (`amazon/chronos-2-tiny` by default).

### Data flow
```
POS sales data or manual sales ingestion
  → Canonical sales observations
  → Weather, calendar, holiday, event, and promotion enrichment
  → Production forecasting pipeline (Chronos-2)
  → Forecast backtesting and model evaluation
  → Item-level demand forecast (low/expected/high)
  → Recipe and ingredient conversion
  → Inventory on hand subtraction
  → Supplier constraints and case-size rounding
  → Recommended supplier orders
  → Manager approval
  → Supplier email submission
```

### Chronos-2 Integration

- Uses `chronos-forecasting>=2.0` with `Chronos2Pipeline`
- Model is lazy-loaded in the worker process (not at API startup)
- Device auto-selected (CUDA > MPS > CPU)
- Set `FORECAST_ENGINE=test_mock` in tests; use `FORECAST_ENGINE=chronos` in production

## Weather System

Uses **Open-Meteo** as the weather provider. Covariates fetched:
- `temp_high_c`, `temp_low_c`, `precipitation_mm`, `snowfall_mm`, `wind_speed_kph`, `humidity_pct`

## Calendar System

Calendar covariates (weekends, holidays) are generated internally using the `holidays` library and stored in `covariate_observations`.

## Backtesting

Backtesting uses a holdout window (7, 14, or 30 days). Metrics: MAE, RMSE, Mean Error, WAPE, Bias Direction.

## Ordering Recommendations

The ordering engine:
1. Retrieves forecast results
2. Converts demand to ingredient needs via recipes
3. Subtracts current inventory
4. Applies safety stock (10%)
5. Rounds up to supplier case sizes
6. Groups by supplier

## Supplier Email Workflow

1. Create order recommendation → generates draft supplier orders
2. Approve supplier order (`POST /supplier-orders/{id}/approve`)
3. Send email (`POST /supplier-orders/{id}/send-email`)

## POS Integration

Square POS provider implemented. Supports location sync, item sync, order sync, and webhook handling.

## Background Scheduler

The RQ worker boots with `with_scheduler=True` and registers three self-rescheduling
periodic tasks on startup (`app.workers.scheduler.bootstrap_schedule`):

| Job ID                              | Schedule (UTC) | What it does                                            |
| ----------------------------------- | -------------- | ------------------------------------------------------- |
| `scheduled_daily_calendar_refresh`  | 01:00          | Extends calendar covariates 90 days forward             |
| `scheduled_daily_weather_sync`      | 02:00          | Enqueues a weather sync job for every active location   |
| `scheduled_daily_pos_sync`          | 03:00          | Enqueues a POS sync job for every active connection     |

Each task re-enqueues itself at the next slot inside a `finally` block so the
schedule survives task failures. Set `WORKER_BOOTSTRAP_SCHEDULE=0` on the worker
to skip the bootstrap (useful when running scheduling out-of-band).

## Database Setup

```bash
# Start postgres (or use Docker Compose)
docker compose up postgres -d

# Run migrations
uv run alembic upgrade head
```

## Environment Variables

Copy `.env.example` to `.env` and configure:

```env
DATABASE_URL=postgresql+psycopg://restaurant:restaurant@localhost:5432/restaurant_intelligence
REDIS_URL=redis://localhost:6379/0
CHRONOS_MODEL_ID=amazon/chronos-2-tiny
FORECAST_ENGINE=chronos
EMAIL_PROVIDER=resend
RESEND_API_KEY=your_key_here
```

## Docker Compose

```bash
docker compose up --build
```

Services: `api`, `worker`, `postgres`, `redis`, `migrate` (one-shot).

The `migrate` service runs `alembic upgrade head` before `api` and `worker`
start, so the database is ready before traffic is accepted.

## Running

```bash
# Install dependencies
uv sync --dev

# Run migrations
uv run alembic upgrade head

# Start API
uv run uvicorn app.main:app --reload

# Start worker
uv run python -m app.workers.worker

# Generate sample data
uv run python scripts/generate_sample_data.py

# Run forecast smoke test (mock mode)
uv run python scripts/run_forecast_smoke_test.py --mock

# Run tests
uv run pytest

# Lint
uv run ruff check .

# Format
uv run ruff format --check .
```

## Current Production Considerations

- Set `CHRONOS_MODEL_ID=amazon/chronos-2` (full model) for production; `amazon/chronos-2-tiny` for development
- Set `FORECAST_ENGINE=chronos` in production; `FORECAST_ENGINE=test_mock` in tests only
- Set `EMAIL_PROVIDER=resend` with a real `RESEND_API_KEY` for email delivery
- Configure `SQUARE_ACCESS_TOKEN` for POS sync
- Set a strong `SECRET_KEY` in production

## Known Limitations

- Chronos-2 model download requires internet access on first run
- `amazon/chronos-2` is a large model (~1.5GB); `amazon/chronos-2-tiny` is used by default
- Square POS token refresh is not yet automated
- Postmark email provider is not yet implemented (use Resend)

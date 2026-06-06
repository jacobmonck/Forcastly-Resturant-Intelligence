#!/usr/bin/env python3
"""
Forecast smoke test. Runs the full forecast pipeline end to end.

Usage:
    uv run python scripts/run_forecast_smoke_test.py --mock   # mock engine (no model download)
    uv run python scripts/run_forecast_smoke_test.py          # real Chronos-2 engine
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Parse args early so DATABASE_URL is set before any app imports (get_settings is lru_cached)
_parser = argparse.ArgumentParser(description="Forecast smoke test", add_help=False)
_parser.add_argument("--mock", action="store_true")
_known, _ = _parser.parse_known_args()

if _known.mock:
    os.environ["FORECAST_ENGINE"] = "test_mock"
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"
else:
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+psycopg://restaurant:restaurant@localhost:5432/restaurant_intelligence",
    )
    os.environ["FORECAST_ENGINE"] = "chronos"


def main():
    parser = argparse.ArgumentParser(description="Forecast smoke test")
    parser.add_argument("--mock", action="store_true", help="Use mock engine instead of Chronos-2")
    args = parser.parse_args()

    if args.mock:
        print("Using mock forecast engine with in-memory SQLite.")
    else:
        print("Using real Chronos-2 engine (model will be downloaded if needed).")

    import holidays as holidays_lib
    from sqlalchemy import select

    # Import all models to register them with SQLAlchemy metadata
    import app.modules.businesses.models  # noqa: F401, E402
    import app.modules.email.models  # noqa: F401, E402
    import app.modules.forecasting.models  # noqa: F401, E402
    import app.modules.inventory.models  # noqa: F401, E402
    import app.modules.items.models  # noqa: F401, E402
    import app.modules.jobs.models  # noqa: F401, E402
    import app.modules.locations.models  # noqa: F401, E402
    import app.modules.notifications.models  # noqa: F401, E402
    import app.modules.ordering.models  # noqa: F401, E402
    import app.modules.pos_integrations.models  # noqa: F401, E402
    import app.modules.recipes.models  # noqa: F401, E402
    import app.modules.suppliers.models  # noqa: F401, E402
    import app.modules.users.models  # noqa: F401, E402
    import app.modules.weather.models  # noqa: F401, E402
    from app.database import Base, get_engine, get_session_factory
    from app.modules.businesses.models import Business
    from app.modules.forecasting.models import ForecastResult, SalesObservation
    from app.modules.items.models import Item, ItemLocation
    from app.modules.locations.models import Location
    from app.modules.weather.models import CovariateObservation
    from app.workers.tasks.forecast_tasks import _execute_forecast

    engine = get_engine()
    Base.metadata.create_all(engine)
    factory = get_session_factory()

    us_holidays = holidays_lib.country_holidays("US")

    with factory() as db:
        slug = f"smoke-test-{uuid.uuid4().hex[:6]}"
        biz = Business(id=uuid.uuid4(), name="Smoke Test Biz", slug=slug, timezone="UTC")
        db.add(biz)
        db.flush()
        print(f"Created business: {biz.id}")

        loc = Location(
            id=uuid.uuid4(),
            business_id=biz.id,
            name="Main Street",
            country="US",
            timezone="UTC",
            latitude=41.8781,
            longitude=-87.6298,
        )
        db.add(loc)

        item = Item(
            id=uuid.uuid4(),
            business_id=biz.id,
            name="Signature Burger",
            unit="each",
            is_forecastable=True,
        )
        db.add(item)
        db.flush()

        il = ItemLocation(id=uuid.uuid4(), item_id=item.id, location_id=loc.id, business_id=biz.id)
        db.add(il)
        db.flush()

        today = date.today()
        history_start = today - timedelta(days=90)
        history_end = today - timedelta(days=1)
        future_end = today + timedelta(days=7)

        import random

        rng = random.Random(42)

        current = history_start
        while current <= history_end:
            is_weekend = current.weekday() >= 5
            is_holiday = current in us_holidays
            for kind, fv, bv in [
                ("temp_high_c", rng.uniform(10, 30), None),
                ("temp_low_c", rng.uniform(5, 20), None),
                ("precipitation_mm", max(0, rng.gauss(1, 2)), None),
                ("snowfall_mm", 0.0, None),
                ("is_weekend", None, is_weekend),
                ("is_holiday", None, is_holiday),
                ("promotion_active", None, False),
                ("discount_pct", 0.0, None),
            ]:
                db.add(
                    CovariateObservation(
                        id=uuid.uuid4(),
                        business_id=biz.id,
                        location_id=loc.id,
                        date=current,
                        kind=kind,
                        float_value=fv,
                        bool_value=bv,
                        source="smoke_test",
                    )
                )
            units = max(0, rng.gauss(30, 5) * (1.2 if is_weekend else 1.0))
            db.add(
                SalesObservation(
                    id=uuid.uuid4(),
                    business_id=biz.id,
                    location_id=loc.id,
                    item_id=item.id,
                    date=current,
                    units_sold=round(units, 1),
                    source="smoke_test",
                )
            )
            current += timedelta(days=1)

        current = today
        while current <= future_end:
            is_weekend = current.weekday() >= 5
            is_holiday = current in us_holidays
            for kind, fv, bv in [
                ("temp_high_c", rng.uniform(15, 32), None),
                ("temp_low_c", rng.uniform(8, 22), None),
                ("precipitation_mm", max(0, rng.gauss(1, 2)), None),
                ("snowfall_mm", 0.0, None),
                ("is_weekend", None, is_weekend),
                ("is_holiday", None, is_holiday),
                ("promotion_active", None, False),
                ("discount_pct", 0.0, None),
            ]:
                db.add(
                    CovariateObservation(
                        id=uuid.uuid4(),
                        business_id=biz.id,
                        location_id=loc.id,
                        date=current,
                        kind=kind,
                        float_value=fv,
                        bool_value=bv,
                        source="smoke_test",
                    )
                )
            current += timedelta(days=1)

        db.commit()
        print("Inserted 90 days of history + 7 days of future covariates.")

        from app.modules.forecasting.models import ForecastJob

        forecast_job = ForecastJob(
            id=uuid.uuid4(),
            business_id=biz.id,
            status="running",
            horizon_days=7,
            model_id="smoke-test",
            forecast_start_date=today,
            forecast_end_date=today + timedelta(days=6),
        )
        db.add(forecast_job)
        db.commit()

        print("Running forecast...")
        try:
            _execute_forecast(db, forecast_job)
            forecast_job.status = "completed"
            db.commit()
            print("Forecast completed successfully.")
        except Exception as e:
            print(f"Forecast failed: {e}")
            sys.exit(1)

        results = db.scalars(
            select(ForecastResult).where(ForecastResult.forecast_job_id == forecast_job.id)
        ).all()

        if not results:
            print("ERROR: No forecast results stored!")
            sys.exit(1)

        print(f"\nForecast results ({len(results)} rows):")
        print(f"{'Date':<12} {'Low':>8} {'Expected':>10} {'High':>8}")
        print("-" * 42)
        for r in sorted(results, key=lambda x: x.date):
            print(
                f"{r.date!s:<12} {r.predicted_units_low:>8.1f} {r.predicted_units_expected:>10.1f} {r.predicted_units_high:>8.1f}"
            )

        print(f"\nSmoke test PASSED. {len(results)} forecast results stored.")


if __name__ == "__main__":
    main()

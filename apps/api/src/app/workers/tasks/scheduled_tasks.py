"""
Self-rescheduling periodic tasks.

Each task does its work and then re-enqueues itself via RQ's built-in scheduler
(enabled by `worker.work(with_scheduler=True)`). The scheduler bootstrap in
`app.workers.scheduler` ensures the first run is enqueued.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import select

logger = logging.getLogger(__name__)


# ── Scheduled job identifiers (idempotency keys) ──────────────────────────────

JOB_ID_DAILY_WEATHER = "scheduled_daily_weather_sync"
JOB_ID_DAILY_POS = "scheduled_daily_pos_sync"
JOB_ID_DAILY_CALENDAR = "scheduled_daily_calendar_refresh"
JOB_ID_WEEKLY_ENGINE_EVAL = "scheduled_weekly_engine_evaluation"
JOB_ID_DAILY_DRIFT_CHECK = "scheduled_daily_drift_check"


# ── Time helpers ──────────────────────────────────────────────────────────────


def _next_run_at(hour: int, minute: int = 0) -> datetime:
    """Return the next UTC datetime at the given hour:minute.

    If the time already passed today, returns tomorrow's slot.
    """
    now = datetime.now(UTC)
    candidate = datetime.combine(now.date(), time(hour, minute), tzinfo=UTC)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def _reschedule(job_id: str, func: object, next_run: datetime) -> None:
    """Re-enqueue this scheduled task for the next slot."""
    from app.modules.jobs.queue import get_forecast_queue

    q = get_forecast_queue()
    q.enqueue_at(next_run, func, job_id=job_id, job_timeout=600)
    logger.info("Rescheduled %s for %s", job_id, next_run.isoformat())


# ── Daily weather sync: 02:00 UTC ─────────────────────────────────────────────


def daily_weather_sync() -> None:
    """Enqueue weather sync for every active location, then re-schedule."""
    from app.database import get_session_factory
    from app.modules.jobs.queue import enqueue_weather_sync
    from app.modules.locations.models import Location

    enqueued = 0
    try:
        factory = get_session_factory()
        with factory() as db:
            stmt = select(Location).where(Location.is_active.is_(True))
            for loc in db.scalars(stmt).all():
                enqueue_weather_sync(str(loc.id), days_back=7)
                enqueued += 1
        logger.info("daily_weather_sync: enqueued %d location syncs", enqueued)
    except Exception as exc:  # noqa: BLE001
        logger.exception("daily_weather_sync tick failed: %s", exc)
    finally:
        _reschedule(JOB_ID_DAILY_WEATHER, daily_weather_sync, _next_run_at(2, 0))


# ── Daily POS sync: 03:00 UTC ─────────────────────────────────────────────────


def daily_pos_sync() -> None:
    """Enqueue POS sync for every active connection, then re-schedule."""
    from app.database import get_session_factory
    from app.modules.jobs.queue import get_forecast_queue
    from app.modules.pos_integrations.models import POSConnection
    from app.workers.tasks.pos_sync_tasks import run_pos_sync

    enqueued = 0
    try:
        factory = get_session_factory()
        with factory() as db:
            stmt = select(POSConnection).where(POSConnection.is_active.is_(True))
            q = get_forecast_queue()
            for conn in db.scalars(stmt).all():
                q.enqueue(run_pos_sync, str(conn.id), "orders", job_timeout=1800)
                enqueued += 1
        logger.info("daily_pos_sync: enqueued %d connection syncs", enqueued)
    except Exception as exc:  # noqa: BLE001
        logger.exception("daily_pos_sync tick failed: %s", exc)
    finally:
        _reschedule(JOB_ID_DAILY_POS, daily_pos_sync, _next_run_at(3, 0))


# ── Daily calendar refresh: 01:00 UTC (extends calendar 90 days forward) ─────


def weekly_engine_evaluation() -> None:
    """Enqueue per-business engine evaluation for every active business, then re-schedule a week out.

    The actual rolling backtest race happens inside `run_engine_evaluation`
    on the worker; here we just fan out one job per tenant. We reschedule
    `tomorrow + 6 days` so subsequent runs land ~7 days apart at the same
    UTC hour, even though the shared scheduler bootstrap thinks of slots in
    daily terms.
    """
    from app.database import get_session_factory
    from app.modules.businesses.models import Business
    from app.modules.jobs.queue import enqueue_engine_evaluation

    enqueued = 0
    try:
        factory = get_session_factory()
        with factory() as db:
            stmt = select(Business).where(Business.is_active.is_(True))
            for biz in db.scalars(stmt).all():
                enqueue_engine_evaluation(str(biz.id))
                enqueued += 1
        logger.info("weekly_engine_evaluation: enqueued %d business evaluations", enqueued)
    except Exception as exc:  # noqa: BLE001
        logger.exception("weekly_engine_evaluation tick failed: %s", exc)
    finally:
        next_run = _next_run_at(4, 0) + timedelta(days=6)
        _reschedule(JOB_ID_WEEKLY_ENGINE_EVAL, weekly_engine_evaluation, next_run)


def daily_drift_check() -> None:
    """Compute recent rolling WAPE per business, enqueue retrains for the drifted ones.

    Cheap to run daily — does one indexed join per business and only enqueues
    work when the threshold is crossed. The actual training is async on the
    worker; this task returns as soon as the queue accepts the jobs.
    """
    from app.database import get_session_factory
    from app.modules.forecasting.drift import check_and_enqueue_retrains

    try:
        factory = get_session_factory()
        with factory() as db:
            summary = check_and_enqueue_retrains(db)
        retrained = sum(1 for v in summary.values() if v.get("action") == "retrain_enqueued")
        logger.info(
            "daily_drift_check: examined %d models, enqueued %d retrains",
            len(summary), retrained,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("daily_drift_check tick failed: %s", exc)
    finally:
        _reschedule(JOB_ID_DAILY_DRIFT_CHECK, daily_drift_check, _next_run_at(5, 0))


def daily_calendar_refresh() -> None:
    """Refresh calendar covariates for every active location, then re-schedule."""
    from datetime import date
    from datetime import timedelta as td

    from app.database import get_session_factory
    from app.modules.locations.models import Location
    from app.modules.weather.calendar_service import CalendarService

    refreshed = 0
    try:
        factory = get_session_factory()
        with factory() as db:
            stmt = select(Location).where(Location.is_active.is_(True))
            svc = CalendarService(db)
            today = date.today()
            for loc in db.scalars(stmt).all():
                try:
                    svc.generate(
                        business_id=loc.business_id,
                        location_id=loc.id,
                        start_date=today,
                        end_date=today + td(days=90),
                        country_code=loc.country or "US",
                    )
                    refreshed += 1
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Calendar refresh failed for loc %s: %s", loc.id, exc)
            db.commit()
        logger.info("daily_calendar_refresh: refreshed calendars for %d locations", refreshed)
    except Exception as exc:  # noqa: BLE001
        logger.exception("daily_calendar_refresh tick failed: %s", exc)
    finally:
        _reschedule(JOB_ID_DAILY_CALENDAR, daily_calendar_refresh, _next_run_at(1, 0))


# ── Registry used by bootstrap ────────────────────────────────────────────────

SCHEDULED_TASKS: list[tuple[str, object, int, int]] = [
    # (job_id, task_func, hour_utc, minute_utc)
    (JOB_ID_DAILY_CALENDAR, daily_calendar_refresh, 1, 0),
    (JOB_ID_DAILY_WEATHER, daily_weather_sync, 2, 0),
    (JOB_ID_DAILY_POS, daily_pos_sync, 3, 0),
    # Bootstraps as a daily 04:00 slot, but self-reschedules ~7 days out.
    (JOB_ID_WEEKLY_ENGINE_EVAL, weekly_engine_evaluation, 4, 0),
    # Drift check runs after the daily POS sync has landed fresh actuals to
    # compare against — gives us yesterday's data in the rolling window.
    (JOB_ID_DAILY_DRIFT_CHECK, daily_drift_check, 5, 0),
]

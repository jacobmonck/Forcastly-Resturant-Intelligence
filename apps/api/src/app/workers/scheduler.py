"""
RQ Scheduler bootstrap.

Run once to register the recurring periodic tasks with RQ's built-in
scheduler (the same scheduler that the worker enables via
`worker.work(with_scheduler=True)`).

Tasks defined in `app.workers.tasks.scheduled_tasks` re-enqueue themselves
after each tick, so we only need to ensure each one is enqueued once.

Usage:
    uv run python -m app.workers.scheduler
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from rq.exceptions import NoSuchJobError
from rq.job import Job

from app.config import get_settings
from app.logging_config import configure_logging
from app.modules.jobs.queue import get_forecast_queue, get_redis_connection
from app.workers.tasks.scheduled_tasks import SCHEDULED_TASKS, _next_run_at

logger = logging.getLogger(__name__)


def bootstrap_schedule(replace: bool = False) -> list[str]:
    """Ensure every entry in SCHEDULED_TASKS is enqueued at its next slot.

    If `replace` is True, any existing scheduled jobs with matching IDs are
    deleted first. Otherwise, existing scheduled jobs are left in place.
    Returns the list of job ids that were registered.
    """
    conn = get_redis_connection()
    q = get_forecast_queue()
    registered: list[str] = []

    for job_id, func, hour, minute in SCHEDULED_TASKS:
        try:
            existing = Job.fetch(job_id, connection=conn)
        except NoSuchJobError:
            existing = None

        if existing is not None and not replace:
            logger.info("Scheduled job already registered: %s", job_id)
            continue

        if existing is not None and replace:
            try:
                existing.delete()
                logger.info("Deleted existing scheduled job: %s", job_id)
            except Exception:  # noqa: BLE001
                logger.warning("Failed to delete existing job %s", job_id)

        next_run = _next_run_at(hour, minute)
        q.enqueue_at(next_run, func, job_id=job_id, job_timeout=600)
        logger.info("Scheduled %s for %s", job_id, next_run.isoformat())
        registered.append(job_id)

    return registered


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Bootstrapping RQ scheduler at %s", datetime.now(UTC).isoformat())
    registered = bootstrap_schedule(replace=False)
    logger.info(
        "Scheduler bootstrap complete. %d new job(s) registered.",
        len(registered),
    )


if __name__ == "__main__":
    main()

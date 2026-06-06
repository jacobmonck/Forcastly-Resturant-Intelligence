"""
RQ worker entrypoint.

Starts an RQ worker that processes the "forecasts" queue. The worker is
started with `with_scheduler=True` so RQ's built-in scheduler will move
jobs registered via `enqueue_at` / `enqueue_in` into the queue when their
scheduled time arrives.

On startup, the worker also runs the scheduler bootstrap so the recurring
periodic tasks (weather sync, POS sync, calendar refresh) are registered
if they haven't been already.
"""

from __future__ import annotations

import logging
import os

from rq import Worker

# Import all models so SQLAlchemy can resolve cross-module relationships
# when tasks running in this worker process query them.
import app.modules.businesses.models  # noqa: F401
import app.modules.email.models  # noqa: F401
import app.modules.forecasting.models  # noqa: F401
import app.modules.inventory.models  # noqa: F401
import app.modules.items.models  # noqa: F401
import app.modules.jobs.models  # noqa: F401
import app.modules.locations.models  # noqa: F401
import app.modules.notifications.models  # noqa: F401
import app.modules.ordering.models  # noqa: F401
import app.modules.pos_integrations.models  # noqa: F401
import app.modules.recipes.models  # noqa: F401
import app.modules.suppliers.models  # noqa: F401
import app.modules.users.models  # noqa: F401
import app.modules.weather.models  # noqa: F401
from app.config import get_settings
from app.logging_config import configure_logging
from app.modules.jobs.queue import get_forecast_queue, get_redis_connection

logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Starting RQ worker (env=%s)…", settings.app_env)

    # Bootstrap recurring scheduled tasks unless explicitly disabled.
    if os.environ.get("WORKER_BOOTSTRAP_SCHEDULE", "1") == "1":
        try:
            from app.workers.scheduler import bootstrap_schedule

            registered = bootstrap_schedule(replace=False)
            logger.info("Scheduler bootstrap: %d new job(s) registered.", len(registered))
        except Exception as exc:  # noqa: BLE001
            logger.exception("Scheduler bootstrap failed: %s", exc)

    conn = get_redis_connection()
    queues = [get_forecast_queue()]

    worker = Worker(queues, connection=conn)
    worker.work(with_scheduler=True)


if __name__ == "__main__":
    main()

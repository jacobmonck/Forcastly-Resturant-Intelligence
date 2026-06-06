from __future__ import annotations

import logging

import redis
from rq import Queue

from app.config import get_settings

logger = logging.getLogger(__name__)

_redis_conn: redis.Redis | None = None
_forecast_queue: Queue | None = None


def get_redis_connection() -> redis.Redis:
    global _redis_conn
    if _redis_conn is None:
        settings = get_settings()
        _redis_conn = redis.from_url(settings.redis_url, decode_responses=False)
    return _redis_conn


def get_forecast_queue() -> Queue:
    global _forecast_queue
    if _forecast_queue is None:
        _forecast_queue = Queue("forecasts", connection=get_redis_connection())
    return _forecast_queue


def check_redis_connection() -> bool:
    try:
        conn = get_redis_connection()
        conn.ping()
        return True
    except Exception:
        return False


def enqueue_forecast_job(job_id: str) -> None:
    from app.workers.tasks.forecast_tasks import run_forecast_job

    q = get_forecast_queue()
    q.enqueue(run_forecast_job, job_id, job_timeout=3600)
    logger.info("Enqueued forecast job %s", job_id)


def enqueue_backtest_job(job_id: str) -> None:
    from app.workers.tasks.forecast_tasks import run_backtest_job

    q = get_forecast_queue()
    q.enqueue(run_backtest_job, job_id, job_timeout=3600)
    logger.info("Enqueued backtest job %s", job_id)


def enqueue_weather_sync(location_id: str, days_back: int = 365) -> None:
    from app.workers.tasks.weather_tasks import run_weather_sync

    q = get_forecast_queue()
    q.enqueue(run_weather_sync, location_id, days_back, job_timeout=300)


def enqueue_email(supplier_order_id: str) -> None:
    from app.workers.tasks.email_tasks import send_supplier_order_email

    q = get_forecast_queue()
    q.enqueue(send_supplier_order_email, supplier_order_id, job_timeout=120)


def enqueue_engine_evaluation(business_id: str) -> None:
    from app.workers.tasks.engine_eval_tasks import run_engine_evaluation

    q = get_forecast_queue()
    # 9 inline backtests can take a few minutes; give it generous headroom.
    q.enqueue(run_engine_evaluation, business_id, job_timeout=3600)
    logger.info("Enqueued engine evaluation for business %s", business_id)


def enqueue_model_training(business_id: str, model_kind: str = "lightgbm") -> None:
    from app.workers.tasks.model_training_tasks import train_business_model

    q = get_forecast_queue()
    # Training touches every series and re-trains end-to-end; LightGBM bundles
    # for a hundred-item tenant are still under a minute, but Chronos LoRA
    # (future) is going to want this headroom.
    q.enqueue(train_business_model, business_id, model_kind, job_timeout=3600)
    logger.info(
        "Enqueued model training for business %s (kind=%s)", business_id, model_kind
    )

"""Tests for the RQ scheduler bootstrap logic."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch


def test_scheduled_tasks_registry_complete():
    """Every entry in SCHEDULED_TASKS has a valid (job_id, callable, hour, minute) tuple."""
    from app.workers.tasks.scheduled_tasks import SCHEDULED_TASKS

    assert len(SCHEDULED_TASKS) >= 3
    for entry in SCHEDULED_TASKS:
        assert len(entry) == 4
        job_id, func, hour, minute = entry
        assert isinstance(job_id, str) and job_id.startswith("scheduled_")
        assert callable(func)
        assert 0 <= hour <= 23
        assert 0 <= minute <= 59


def test_next_run_at_returns_future_datetime():
    from app.workers.tasks.scheduled_tasks import _next_run_at

    result = _next_run_at(2, 0)
    assert isinstance(result, datetime)
    assert result.tzinfo == UTC
    assert result > datetime.now(UTC)


def test_bootstrap_enqueues_each_task():
    """bootstrap_schedule enqueues every task that is not already scheduled."""
    from app.workers.scheduler import bootstrap_schedule
    from app.workers.tasks.scheduled_tasks import SCHEDULED_TASKS

    fake_queue = MagicMock()

    with (
        patch("app.workers.scheduler.get_forecast_queue", return_value=fake_queue),
        patch("app.workers.scheduler.get_redis_connection", return_value=MagicMock()),
        patch("app.workers.scheduler.Job.fetch") as fetch_mock,
    ):
        from rq.exceptions import NoSuchJobError

        fetch_mock.side_effect = NoSuchJobError()
        registered = bootstrap_schedule(replace=False)

    assert len(registered) == len(SCHEDULED_TASKS)
    assert fake_queue.enqueue_at.call_count == len(SCHEDULED_TASKS)


def test_bootstrap_skips_existing_jobs_when_not_replacing():
    """bootstrap_schedule leaves existing scheduled jobs in place by default."""
    from app.workers.scheduler import bootstrap_schedule

    fake_queue = MagicMock()
    fake_job = MagicMock()

    with (
        patch("app.workers.scheduler.get_forecast_queue", return_value=fake_queue),
        patch("app.workers.scheduler.get_redis_connection", return_value=MagicMock()),
        patch("app.workers.scheduler.Job.fetch", return_value=fake_job),
    ):
        registered = bootstrap_schedule(replace=False)

    assert registered == []
    fake_queue.enqueue_at.assert_not_called()


def test_bootstrap_replaces_existing_jobs_when_requested():
    """bootstrap_schedule(replace=True) deletes existing entries and re-enqueues."""
    from app.workers.scheduler import bootstrap_schedule
    from app.workers.tasks.scheduled_tasks import SCHEDULED_TASKS

    fake_queue = MagicMock()
    fake_job = MagicMock()

    with (
        patch("app.workers.scheduler.get_forecast_queue", return_value=fake_queue),
        patch("app.workers.scheduler.get_redis_connection", return_value=MagicMock()),
        patch("app.workers.scheduler.Job.fetch", return_value=fake_job),
    ):
        registered = bootstrap_schedule(replace=True)

    assert len(registered) == len(SCHEDULED_TASKS)
    assert fake_job.delete.call_count == len(SCHEDULED_TASKS)
    assert fake_queue.enqueue_at.call_count == len(SCHEDULED_TASKS)

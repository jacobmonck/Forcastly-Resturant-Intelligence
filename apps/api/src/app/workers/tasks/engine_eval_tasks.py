"""
Worker entrypoint for the rolling backtest engine evaluator.

Kept in its own module (not lumped into forecast_tasks.py) because the
evaluator's lifecycle is independent — it's triggered weekly by the scheduler
or on-demand from `POST /businesses/{id}/forecast-engine/evaluate`, and the
inner work is orchestrated by `engine_evaluator.evaluate_business`.
"""

from __future__ import annotations

import logging
import uuid

from app.database import get_session_factory

logger = logging.getLogger(__name__)


def run_engine_evaluation(business_id: str) -> None:
    """Race candidate engines for one business and persist the winners."""
    from app.modules.forecasting.engine_evaluator import evaluate_business

    bid = uuid.UUID(business_id)
    factory = get_session_factory()
    with factory() as db:
        try:
            summary = evaluate_business(bid, db)
            winners = {b: r.get("winner") for b, r in summary.items()}
            logger.info("Engine evaluation complete for biz %s — winners: %s", business_id, winners)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Engine evaluation failed for biz %s: %s", business_id, exc)
            raise

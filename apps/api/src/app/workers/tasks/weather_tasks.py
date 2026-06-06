from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

logger = logging.getLogger(__name__)


def run_weather_sync(location_id: str, days_back: int = 365) -> None:
    from sqlalchemy import select

    from app.database import get_session_factory
    from app.modules.locations.models import Location
    from app.modules.weather.service import WeatherService

    factory = get_session_factory()
    with factory() as db:
        stmt = select(Location).where(Location.id == uuid.UUID(location_id))
        location = db.scalar(stmt)
        if not location:
            logger.error("Location %s not found for weather sync.", location_id)
            return

        svc = WeatherService(db)
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)

        try:
            count = svc.sync_historical(
                business_id=location.business_id,
                location_id=location.id,
                start_date=start_date,
                end_date=end_date,
            )
            db.commit()
            logger.info("Weather sync for location %s: %d rows upserted", location_id, count)
        except Exception as e:
            logger.error("Weather sync failed for location %s: %s", location_id, e)

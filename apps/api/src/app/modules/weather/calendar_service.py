from __future__ import annotations

import uuid
from datetime import date, timedelta

import holidays
from sqlalchemy.orm import Session

from app.modules.forecasting.repository import CovariateRepository
from app.shared.timestamps import utcnow


class CalendarService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.cov_repo = CovariateRepository(db)

    def generate(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        start_date: date,
        end_date: date,
        country_code: str = "US",
        subdivision: str | None = None,
    ) -> int:
        try:
            holiday_calendar = holidays.country_holidays(country_code, subdiv=subdivision)
        except (KeyError, NotImplementedError):
            holiday_calendar = {}

        now = utcnow()
        rows = []
        current = start_date
        while current <= end_date:
            is_weekend = current.weekday() >= 5
            is_holiday = current in holiday_calendar

            for kind, float_v, bool_v in [
                ("is_weekend", None, is_weekend),
                ("is_holiday", None, is_holiday),
                ("promotion_active", None, False),
                ("discount_pct", 0.0, None),
            ]:
                rows.append(
                    {
                        "business_id": business_id,
                        "location_id": location_id,
                        "date": current,
                        "kind": kind,
                        "float_value": float_v,
                        "int_value": None,
                        "bool_value": bool_v,
                        "source": "calendar",
                        "created_at": now,
                        "updated_at": now,
                    }
                )

            current += timedelta(days=1)

        created, updated = self.cov_repo.upsert_batch(rows)
        return created + updated

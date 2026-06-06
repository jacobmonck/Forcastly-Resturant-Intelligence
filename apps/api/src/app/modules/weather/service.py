from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy.orm import Session

from app.exceptions import ValidationError
from app.modules.forecasting.repository import CovariateRepository
from app.modules.locations.repository import LocationRepository
from app.modules.weather.open_meteo import OpenMeteoWeatherProvider
from app.modules.weather.provider import WeatherDataPoint
from app.shared.timestamps import utcnow

WEATHER_KINDS = [
    "temp_high_c",
    "temp_low_c",
    "precipitation_mm",
    "snowfall_mm",
    "wind_speed_kph",
    "humidity_pct",
]


class WeatherService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.cov_repo = CovariateRepository(db)
        self.loc_repo = LocationRepository(db)
        self.provider = OpenMeteoWeatherProvider()

    def sync_historical(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        start_date: date,
        end_date: date,
    ) -> int:
        location = self.loc_repo.get_by_id(location_id, business_id)
        if not location:
            raise ValidationError(f"Location {location_id} not found.")
        if location.latitude is None or location.longitude is None:
            raise ValidationError(
                f"Location {location_id} has no lat/lon — cannot fetch weather.",
                details={"location_id": str(location_id)},
            )

        points = self.provider.fetch_historical(
            latitude=location.latitude,
            longitude=location.longitude,
            start_date=start_date,
            end_date=end_date,
        )
        return self._upsert_points(business_id, location_id, points)

    def sync_forecast(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        days_ahead: int = 14,
    ) -> int:
        location = self.loc_repo.get_by_id(location_id, business_id)
        if not location:
            raise ValidationError(f"Location {location_id} not found.")
        if location.latitude is None or location.longitude is None:
            raise ValidationError(
                f"Location {location_id} has no lat/lon — cannot fetch weather.",
                details={"location_id": str(location_id)},
            )

        points = self.provider.fetch_forecast(
            latitude=location.latitude,
            longitude=location.longitude,
            days_ahead=days_ahead,
        )
        return self._upsert_points(business_id, location_id, points)

    def _upsert_points(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        points: list[WeatherDataPoint],
    ) -> int:
        now = utcnow()
        rows = []
        for pt in points:
            for kind, value in [
                ("temp_high_c", pt.temp_high_c),
                ("temp_low_c", pt.temp_low_c),
                ("precipitation_mm", pt.precipitation_mm),
                ("snowfall_mm", pt.snowfall_mm),
                ("wind_speed_kph", pt.wind_speed_kph),
                ("humidity_pct", pt.humidity_pct),
            ]:
                if value is not None:
                    rows.append(
                        {
                            "business_id": business_id,
                            "location_id": location_id,
                            "date": pt.date,
                            "kind": kind,
                            "float_value": value,
                            "int_value": None,
                            "bool_value": None,
                            "source": "open_meteo",
                            "created_at": now,
                            "updated_at": now,
                        }
                    )

        created, updated = self.cov_repo.upsert_batch(rows)
        return created + updated

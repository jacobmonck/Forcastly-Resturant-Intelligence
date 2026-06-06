from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.locations.repository import LocationRepository
from app.modules.weather.models import CovariateObservation
from app.modules.weather.service import WEATHER_KINDS, WeatherService

router = APIRouter(tags=["weather"])


class WeatherSyncHistoryRequest(BaseModel):
    location_id: uuid.UUID
    start_date: date
    end_date: date


class WeatherSyncForecastRequest(BaseModel):
    location_id: uuid.UUID
    days_ahead: int = 14


class CalendarGenerateRequest(BaseModel):
    location_id: uuid.UUID
    start_date: date
    end_date: date
    country_code: str = "US"
    subdivision: str | None = None


class WeatherSyncResponse(BaseModel):
    upserted: int


class WeatherLocationStatus(BaseModel):
    location_id: uuid.UUID
    location_name: str
    has_coordinates: bool
    latest_weather_date: date | None
    earliest_weather_date: date | None
    observation_count: int
    missing_kinds: list[str] = []


class WeatherStatusResponse(BaseModel):
    provider: str = "open_meteo"
    locations: list[WeatherLocationStatus] = []


@router.get("/businesses/{business_id}/weather/status", response_model=WeatherStatusResponse)
def get_weather_status(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> WeatherStatusResponse:
    """Per-location weather coverage summary, used by the Weather page and dashboard.

    Reports the date range of weather covariate observations, whether the
    location has coordinates the provider can use, and which weather kinds
    are missing (drives the "missing weather" warnings).
    """
    loc_repo = LocationRepository(db)
    locations = loc_repo.get_all_active_by_business(business_id)

    statuses: list[WeatherLocationStatus] = []
    for loc in locations:
        stmt = select(
            func.min(CovariateObservation.date),
            func.max(CovariateObservation.date),
            func.count(CovariateObservation.id),
        ).where(
            CovariateObservation.business_id == business_id,
            CovariateObservation.location_id == loc.id,
            CovariateObservation.kind.in_(WEATHER_KINDS),
        )
        earliest, latest, count = db.execute(stmt).one()

        present_kinds_stmt = (
            select(CovariateObservation.kind)
            .where(
                CovariateObservation.business_id == business_id,
                CovariateObservation.location_id == loc.id,
                CovariateObservation.kind.in_(WEATHER_KINDS),
            )
            .distinct()
        )
        present_kinds = set(db.scalars(present_kinds_stmt).all())
        missing = [k for k in WEATHER_KINDS if k not in present_kinds]

        statuses.append(
            WeatherLocationStatus(
                location_id=loc.id,
                location_name=loc.name,
                has_coordinates=loc.latitude is not None and loc.longitude is not None,
                latest_weather_date=latest,
                earliest_weather_date=earliest,
                observation_count=int(count or 0),
                missing_kinds=missing,
            )
        )

    return WeatherStatusResponse(provider="open_meteo", locations=statuses)


@router.post("/businesses/{business_id}/weather/sync-history", response_model=WeatherSyncResponse)
def sync_weather_history(
    business_id: uuid.UUID,
    payload: WeatherSyncHistoryRequest,
    db: Session = Depends(get_db),
) -> WeatherSyncResponse:
    svc = WeatherService(db)
    count = svc.sync_historical(
        business_id=business_id,
        location_id=payload.location_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.commit()
    return WeatherSyncResponse(upserted=count)


@router.post("/businesses/{business_id}/weather/sync-forecast", response_model=WeatherSyncResponse)
def sync_weather_forecast(
    business_id: uuid.UUID,
    payload: WeatherSyncForecastRequest,
    db: Session = Depends(get_db),
) -> WeatherSyncResponse:
    svc = WeatherService(db)
    count = svc.sync_forecast(
        business_id=business_id,
        location_id=payload.location_id,
        days_ahead=payload.days_ahead,
    )
    db.commit()
    return WeatherSyncResponse(upserted=count)


@router.post("/businesses/{business_id}/calendar/generate", response_model=WeatherSyncResponse)
def generate_calendar(
    business_id: uuid.UUID,
    payload: CalendarGenerateRequest,
    db: Session = Depends(get_db),
) -> WeatherSyncResponse:
    from app.modules.weather.calendar_service import CalendarService

    svc = CalendarService(db)
    count = svc.generate(
        business_id=business_id,
        location_id=payload.location_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        country_code=payload.country_code,
        subdivision=payload.subdivision,
    )
    db.commit()
    return WeatherSyncResponse(upserted=count)

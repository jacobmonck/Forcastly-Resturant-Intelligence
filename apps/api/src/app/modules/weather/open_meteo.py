from __future__ import annotations

import logging
from datetime import date

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.exceptions import ExternalServiceError
from app.modules.weather.provider import WeatherDataPoint, WeatherProvider

logger = logging.getLogger(__name__)

HISTORICAL_URL = "/v1/archive"
FORECAST_URL = "/v1/forecast"

_DAILY_PARAMS = (
    "temperature_2m_max,temperature_2m_min,precipitation_sum,"
    "snowfall_sum,windspeed_10m_max,relativehumidity_2m_max,weathercode"
)

HISTORICAL_PARAMS = {
    "hourly": "",
    "daily": _DAILY_PARAMS,
    "timezone": "UTC",
    "wind_speed_unit": "kmh",
}

FORECAST_PARAMS = {
    "daily": _DAILY_PARAMS,
    "timezone": "UTC",
    "wind_speed_unit": "kmh",
}


def _parse_daily_response(data: dict) -> list[WeatherDataPoint]:
    daily = data.get("daily", {})
    dates = daily.get("time", [])
    temp_max = daily.get("temperature_2m_max", [])
    temp_min = daily.get("temperature_2m_min", [])
    precip = daily.get("precipitation_sum", [])
    snow = daily.get("snowfall_sum", [])
    wind = daily.get("windspeed_10m_max", [])
    humidity = daily.get("relativehumidity_2m_max", [])
    code = daily.get("weathercode", [])

    points = []
    for i, d_str in enumerate(dates):
        points.append(
            WeatherDataPoint(
                date=date.fromisoformat(d_str),
                temp_high_c=temp_max[i] if i < len(temp_max) and temp_max[i] is not None else 0.0,
                temp_low_c=temp_min[i] if i < len(temp_min) and temp_min[i] is not None else 0.0,
                precipitation_mm=precip[i] if i < len(precip) and precip[i] is not None else 0.0,
                snowfall_mm=snow[i] if i < len(snow) and snow[i] is not None else 0.0,
                wind_speed_kph=wind[i] if i < len(wind) and wind[i] is not None else None,
                humidity_pct=humidity[i] if i < len(humidity) and humidity[i] is not None else None,
                weather_code=int(code[i]) if i < len(code) and code[i] is not None else None,
            )
        )
    return points


class OpenMeteoWeatherProvider(WeatherProvider):
    def __init__(self) -> None:
        settings = get_settings()
        self._base_url = settings.open_meteo_base_url.rstrip("/")
        self._timeout = settings.open_meteo_timeout_seconds

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def fetch_historical(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> list[WeatherDataPoint]:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            **{k: v for k, v in HISTORICAL_PARAMS.items() if v},
        }
        url = self._base_url + HISTORICAL_URL
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                return _parse_daily_response(resp.json())
        except httpx.HTTPStatusError as e:
            raise ExternalServiceError(
                f"Open-Meteo historical fetch failed: {e.response.status_code}"
            ) from e
        except httpx.RequestError as e:
            raise ExternalServiceError(f"Open-Meteo request error: {e}") from e

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def fetch_forecast(
        self,
        latitude: float,
        longitude: float,
        days_ahead: int = 14,
    ) -> list[WeatherDataPoint]:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "forecast_days": min(days_ahead, 16),
            **{k: v for k, v in FORECAST_PARAMS.items() if v},
        }
        url = self._base_url + FORECAST_URL
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                return _parse_daily_response(resp.json())
        except httpx.HTTPStatusError as e:
            raise ExternalServiceError(
                f"Open-Meteo forecast fetch failed: {e.response.status_code}"
            ) from e
        except httpx.RequestError as e:
            raise ExternalServiceError(f"Open-Meteo request error: {e}") from e

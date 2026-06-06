from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date


class WeatherDataPoint:
    __slots__ = (
        "date",
        "temp_high_c",
        "temp_low_c",
        "precipitation_mm",
        "snowfall_mm",
        "humidity_pct",
        "wind_speed_kph",
        "weather_code",
    )

    def __init__(
        self,
        date: date,
        temp_high_c: float,
        temp_low_c: float,
        precipitation_mm: float,
        snowfall_mm: float,
        humidity_pct: float | None = None,
        wind_speed_kph: float | None = None,
        weather_code: int | None = None,
    ) -> None:
        self.date = date
        self.temp_high_c = temp_high_c
        self.temp_low_c = temp_low_c
        self.precipitation_mm = precipitation_mm
        self.snowfall_mm = snowfall_mm
        self.humidity_pct = humidity_pct
        self.wind_speed_kph = wind_speed_kph
        self.weather_code = weather_code


class WeatherProvider(ABC):
    @abstractmethod
    def fetch_historical(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> list[WeatherDataPoint]: ...

    @abstractmethod
    def fetch_forecast(
        self,
        latitude: float,
        longitude: float,
        days_ahead: int,
    ) -> list[WeatherDataPoint]: ...

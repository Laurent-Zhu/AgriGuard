"""Weather data: Open-Meteo API with mock fallback."""

import json
import logging
import os
from copy import deepcopy
from datetime import date, timedelta
from functools import lru_cache

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

DEFAULT_LAT = 30.5
DEFAULT_LON = 114.3
OPEN_METEO_GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Monthly seasonal averages for central China (mock mode).
SEASONAL_PROFILE = {
    1: {"temp_avg": 4, "humidity": 72, "rainfall_mm": 2.5},
    2: {"temp_avg": 7, "humidity": 74, "rainfall_mm": 3.8},
    3: {"temp_avg": 12, "humidity": 76, "rainfall_mm": 6.5},
    4: {"temp_avg": 18, "humidity": 78, "rainfall_mm": 9.0},
    5: {"temp_avg": 23, "humidity": 80, "rainfall_mm": 12.0},
    6: {"temp_avg": 27, "humidity": 82, "rainfall_mm": 14.5},
    7: {"temp_avg": 30, "humidity": 84, "rainfall_mm": 11.0},
    8: {"temp_avg": 29, "humidity": 83, "rainfall_mm": 9.5},
    9: {"temp_avg": 24, "humidity": 79, "rainfall_mm": 7.0},
    10: {"temp_avg": 18, "humidity": 75, "rainfall_mm": 5.0},
    11: {"temp_avg": 11, "humidity": 73, "rainfall_mm": 3.0},
    12: {"temp_avg": 5, "humidity": 71, "rainfall_mm": 2.0},
}


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def use_mock_weather() -> bool:
    return _env_bool("USE_MOCK_WEATHER", True)


def get_weather_series(location: str, start_date: date, days: int) -> dict:
    """
    Return daily weather for ``days`` starting at ``start_date``.

    Response shape::
        {
            "daily": [{"date", "temp_avg", "humidity", "rainfall_mm"}, ...],
            "is_mock": bool,
            "degraded": bool,  # True when real API failed and mock was used
        }
    """
    if use_mock_weather():
        return {
            "daily": _mock_daily_series(start_date, days),
            "is_mock": True,
            "degraded": False,
        }

    try:
        lat, lon = _resolve_coordinates((location or "").strip(), os.getenv("WEATHER_DEFAULT_COORDS", ""))
        daily = _fetch_open_meteo(lat, lon, start_date, days, getattr(settings, "TIME_ZONE", "Asia/Shanghai"))
        return {"daily": daily, "is_mock": False, "degraded": False}
    except Exception as exc:
        logger.warning("Weather API unavailable, falling back to mock: %s", exc)
        return {
            "daily": _mock_daily_series(start_date, days),
            "is_mock": True,
            "degraded": True,
        }


def _mock_daily_series(start_date: date, days: int) -> list[dict]:
    series = []
    for index in range(days):
        current = start_date + timedelta(days=index)
        profile = SEASONAL_PROFILE[current.month]
        series.append(
            {
                "date": current.isoformat(),
                "temp_avg": profile["temp_avg"],
                "humidity": profile["humidity"],
                "rainfall_mm": profile["rainfall_mm"],
            }
        )
    return series


@lru_cache(maxsize=128)
def _resolve_coordinates(location: str, configured: str) -> tuple[float, float]:
    if configured:
        lat_str, lon_str = configured.split(",", 1)
        return float(lat_str), float(lon_str)

    location = (location or "").strip()
    if not location:
        return DEFAULT_LAT, DEFAULT_LON

    response = requests.get(
        OPEN_METEO_GEOCODE_URL,
        params={"name": location, "count": 1, "language": "zh"},
        timeout=8,
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results") or []
    if not results:
        return DEFAULT_LAT, DEFAULT_LON
    return float(results[0]["latitude"]), float(results[0]["longitude"])


@lru_cache(maxsize=256)
def _fetch_open_meteo(lat: float, lon: float, start_date: date, days: int, time_zone: str) -> list[dict]:
    end_date = start_date + timedelta(days=days - 1)
    response = requests.get(
        OPEN_METEO_FORECAST_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_mean,relative_humidity_2m_mean,precipitation_sum",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "timezone": time_zone,
        },
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    daily = payload.get("daily") or {}
    dates = daily.get("time") or []
    temps = daily.get("temperature_2m_mean") or []
    humidity = daily.get("relative_humidity_2m_mean") or []
    rain = daily.get("precipitation_sum") or []

    series = []
    for index, day in enumerate(dates[:days]):
        series.append(
            {
                "date": day,
                "temp_avg": round(float(temps[index]), 2) if index < len(temps) else 20.0,
                "humidity": round(float(humidity[index]), 2) if index < len(humidity) else 70.0,
                "rainfall_mm": round(float(rain[index]), 2) if index < len(rain) else 0.0,
            }
        )

    if len(series) < days:
        series.extend(_mock_daily_series(start_date + timedelta(days=len(series)), days - len(series)))
    return series[:days]


def load_thresholds() -> dict:
    return deepcopy(_load_thresholds_cached())


@lru_cache(maxsize=1)
def _load_thresholds_cached() -> dict:
    path = settings.BASE_DIR / "data" / "prediction" / "thresholds.json"
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)

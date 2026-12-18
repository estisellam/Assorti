"""Current weather lookup for the home screen (Open-Meteo, no API key).

Only the city name leaves the server. Failures never raise: callers get None.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_TTL_SECONDS = 15 * 60
REQUEST_TIMEOUT_SECONDS = 4.0
MAX_CACHE_ENTRIES = 200


@dataclass(frozen=True)
class WeatherSnapshot:
    city: str
    temperature_c: float
    condition: str


def condition_from_code(code: int) -> str:
    """Map a WMO weather code to a small set of condition keys."""
    if code == 0:
        return "clear"
    if code in (1, 2):
        return "partly_cloudy"
    if code == 3:
        return "cloudy"
    if code in (45, 48):
        return "fog"
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        return "rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code in (95, 96, 99):
        return "storm"
    return "cloudy"


class WeatherService:
    """Looks up and briefly caches the current weather for a city name."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client
        self._cache: dict[str, tuple[float, WeatherSnapshot | None]] = {}

    def get_current(self, city: str) -> WeatherSnapshot | None:
        key = city.strip().lower()
        if not key:
            return None
        now = time.monotonic()
        cached = self._cache.get(key)
        if cached is not None and now - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]
        snapshot = self._fetch(city.strip())
        if len(self._cache) >= MAX_CACHE_ENTRIES:
            oldest = min(self._cache, key=lambda name: self._cache[name][0])
            del self._cache[oldest]
        self._cache[key] = (now, snapshot)
        return snapshot

    def _fetch(self, city: str) -> WeatherSnapshot | None:
        client = self._client or httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS)
        try:
            geo = client.get(GEOCODING_URL, params={"name": city, "count": 1})
            geo.raise_for_status()
            results = geo.json().get("results") or []
            if not results:
                return None
            place = results[0]
            forecast = client.get(
                FORECAST_URL,
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": "temperature_2m,weather_code",
                },
            )
            forecast.raise_for_status()
            current = forecast.json()["current"]
            return WeatherSnapshot(
                city=str(place.get("name") or city),
                temperature_c=round(float(current["temperature_2m"]), 1),
                condition=condition_from_code(int(current["weather_code"])),
            )
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            return None
        finally:
            if self._client is None:
                client.close()


weather_service = WeatherService()

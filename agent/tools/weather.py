"""Fetch current weather for a hub via NOAA api.weather.gov (no API key)."""

from __future__ import annotations

import os
from typing import Any

import requests

USER_AGENT = os.environ.get("NOAA_USER_AGENT", "tracer-cascade-agent/0.1 (contact@example.com)")
TIMEOUT = float(os.environ.get("HTTP_TIMEOUT_SEC", "15"))


def fetch_hub_weather(lat: float, lon: float) -> dict[str, Any]:
    """Return a compact weather summary for cascade scoring."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/geo+json"}
    try:
        points = requests.get(
            f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}",
            headers=headers,
            timeout=TIMEOUT,
        )
        points.raise_for_status()
        hourly_url = points.json().get("properties", {}).get("forecastHourly")
        if not hourly_url:
            return _empty("NOAA forecast URL missing")

        hourly = requests.get(hourly_url, headers=headers, timeout=TIMEOUT)
        hourly.raise_for_status()
        periods = hourly.json().get("properties", {}).get("periods") or []
        if not periods:
            return _empty("No hourly forecast periods")

        now = periods[0]
        wind_mph = _parse_wind_mph(now.get("windSpeed", ""))
        visibility_mi = _parse_visibility_mi(now.get("shortForecast", ""), now.get("detailedForecast", ""))
        precip_pct = now.get("probabilityOfPrecipitation", {}).get("value")
        return {
            "source": "noaa",
            "summary": now.get("shortForecast", "Unknown"),
            "temperature_f": now.get("temperature"),
            "wind_mph": wind_mph,
            "visibility_mi": visibility_mi,
            "precip_probability_pct": precip_pct,
            "is_adverse": _is_adverse(wind_mph, visibility_mi, precip_pct),
        }
    except requests.RequestException as exc:
        return _empty(f"NOAA request failed: {exc}")


def _parse_wind_mph(wind_text: str) -> float | None:
    # e.g. "15 mph", "10 to 15 mph"
    parts = wind_text.replace(" mph", "").split()
    nums = [float(p) for p in parts if p.replace(".", "").isdigit()]
    return max(nums) if nums else None


def _parse_visibility_mi(short: str, detailed: str) -> float | None:
    text = f"{short} {detailed}".lower()
    if "quarter mile" in text or "1/4 mile" in text:
        return 0.25
    if "half mile" in text or "1/2 mile" in text:
        return 0.5
    if "less than" in text and "mile" in text:
        return 1.0
    if "unlimited" in text or "clear" in text:
        return 10.0
    return None


def _is_adverse(wind_mph: float | None, visibility_mi: float | None, precip_pct: int | None) -> bool:
    if wind_mph is not None and wind_mph >= 25:
        return True
    if visibility_mi is not None and visibility_mi <= 3:
        return True
    if precip_pct is not None and precip_pct >= 70:
        return True
    return False


def _empty(reason: str) -> dict[str, Any]:
    return {
        "source": "none",
        "summary": reason,
        "temperature_f": None,
        "wind_mph": None,
        "visibility_mi": None,
        "precip_probability_pct": None,
        "is_adverse": False,
    }

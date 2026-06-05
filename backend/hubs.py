"""Major US hub airports tracked by tracer."""

from __future__ import annotations

from typing import Any

HUBS: list[dict[str, Any]] = [
    {"code": "SFO", "name": "San Francisco", "lat": 37.6213, "lon": -122.3790},
    {"code": "LAX", "name": "Los Angeles", "lat": 33.9416, "lon": -118.4085},
    {"code": "SEA", "name": "Seattle", "lat": 47.4502, "lon": -122.3088},
    {"code": "DEN", "name": "Denver", "lat": 39.8561, "lon": -104.6737},
    {"code": "ORD", "name": "Chicago O'Hare", "lat": 41.9742, "lon": -87.9073},
    {"code": "JFK", "name": "New York JFK", "lat": 40.6413, "lon": -73.7781},
    {"code": "ATL", "name": "Atlanta", "lat": 33.6407, "lon": -84.4277},
    {"code": "DFW", "name": "Dallas/Fort Worth", "lat": 32.8998, "lon": -97.0403},
]

HUB_BY_CODE: dict[str, dict[str, Any]] = {h["code"]: h for h in HUBS}

"""Parse airport feature hashes from Redis."""

from __future__ import annotations

from typing import Any


def parse_number(value: str | None) -> int | float | None:
    if value is None:
        return None
    if "." in value:
        try:
            return float(value)
        except ValueError:
            return value
    try:
        return int(value)
    except ValueError:
        return value


def parse_feature(raw: dict[str, str], airport: str) -> dict[str, Any]:
    parsed = {k: parse_number(v) for k, v in raw.items()}
    parsed["airport_code"] = airport
    arrival = parsed.get("arrival_rate") or 0
    if isinstance(arrival, (int, float)):
        if arrival >= 500:
            parsed["risk_level"] = "high"
        elif arrival >= 200:
            parsed["risk_level"] = "medium"
        else:
            parsed["risk_level"] = "low"
    else:
        parsed["risk_level"] = "unknown"
    return parsed

"""Cascade risk assessment storage and parsing."""

from __future__ import annotations

import json
from typing import Any


def cascade_redis_key(airport_code: str) -> str:
    return f"cascade:airport:{airport_code.upper()}"


def parse_cascade(raw: dict[str, str]) -> dict[str, Any]:
    parsed: dict[str, Any] = dict(raw)
    for field in ("cascade_score", "arrival_rate", "holding_pattern_pct"):
        if field in parsed and parsed[field] is not None:
            try:
                parsed[field] = float(parsed[field])
            except (TypeError, ValueError):
                pass
    if "assessed_at_ms" in parsed and parsed["assessed_at_ms"] is not None:
        try:
            parsed["assessed_at_ms"] = int(float(parsed["assessed_at_ms"]))
        except (TypeError, ValueError):
            pass
    if "factors" in parsed and isinstance(parsed["factors"], str):
        try:
            parsed["factors"] = json.loads(parsed["factors"])
        except json.JSONDecodeError:
            parsed["factors"] = []
    if "cascade_score" in parsed and isinstance(parsed["cascade_score"], (int, float)):
        parsed["cascade_score"] = int(round(parsed["cascade_score"]))
    return parsed


def cascade_to_redis(assessment: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in assessment.items():
        if value is None:
            continue
        if key == "factors":
            out[key] = json.dumps(value)
        else:
            out[key] = str(value)
    return out

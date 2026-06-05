"""Combine streaming features, weather, NOTAMs → cascade risk assessment."""

from __future__ import annotations

import json
import os
import time
from typing import Any

from agent.tools.notams import fetch_hub_notams
from agent.tools.weather import fetch_hub_weather

OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


def assess_hub(
    airport_code: str,
    hub: dict[str, Any],
    feature: dict[str, Any],
) -> dict[str, Any]:
    """Run tool calls and produce a cascade assessment dict."""
    weather = fetch_hub_weather(hub["lat"], hub["lon"])
    notams = fetch_hub_notams(hub["lat"], hub["lon"])

    context = {
        "airport_code": airport_code,
        "hub_name": hub["name"],
        "arrival_rate": feature.get("arrival_rate"),
        "avg_velocity_mps": feature.get("avg_velocity_mps"),
        "holding_pattern_pct": feature.get("holding_pattern_pct"),
        "risk_level": feature.get("risk_level"),
        "weather": weather,
        "notams": notams,
    }

    llm = _try_llm_assessment(context)
    if llm:
        assessment = llm
        source = "llm"
    else:
        assessment = _heuristic_assessment(context)
        source = "heuristic"

    return {
        "airport_code": airport_code,
        "cascade_score": assessment["cascade_score"],
        "summary": assessment["summary"],
        "factors": assessment["factors"],
        "weather_summary": weather.get("summary", ""),
        "notam_summary": notams.get("summary", ""),
        "risk_level": feature.get("risk_level", "unknown"),
        "arrival_rate": feature.get("arrival_rate", 0),
        "holding_pattern_pct": feature.get("holding_pattern_pct", 0),
        "assessed_at_ms": int(time.time() * 1000),
        "source": source,
    }


def _heuristic_assessment(context: dict[str, Any]) -> dict[str, Any]:
    arrival = float(context.get("arrival_rate") or 0)
    holding = float(context.get("holding_pattern_pct") or 0)
    weather = context.get("weather") or {}
    notams = context.get("notams") or {}

    score = 0.0
    factors: list[str] = []

    congestion_pts = min(40, arrival / 15)
    score += congestion_pts
    if arrival >= 200:
        factors.append(f"Arrival rate {int(arrival)} events/5min window (+{congestion_pts:.0f} pts)")

    ground_pts = min(20, holding / 5)
    score += ground_pts
    if holding >= 30:
        factors.append(f"Ground ops {holding:.0f}% (+{ground_pts:.0f} pts)")

    if weather.get("is_adverse"):
        score += 20
        factors.append(f"Adverse weather: {weather.get('summary')} (+20 pts)")

    notam_count = int(notams.get("count") or 0)
    if notam_count > 0:
        notam_pts = min(20, notam_count * 5)
        score += notam_pts
        factors.append(f"{notam_count} NOTAM(s) near hub (+{notam_pts:.0f} pts)")

    score = int(min(100, max(0, round(score))))

    if score >= 70:
        summary = (
            f"High cascade risk at {context['airport_code']}: congestion and external factors "
            f"may propagate delays to downstream legs."
        )
    elif score >= 40:
        summary = (
            f"Elevated cascade risk at {context['airport_code']}: monitor inbound banks and "
            f"turnaround times."
        )
    else:
        summary = f"Normal cascade outlook at {context['airport_code']}."

    if not factors:
        factors.append("Traffic within normal thresholds.")

    return {"cascade_score": score, "summary": summary, "factors": factors}


def _try_llm_assessment(context: dict[str, Any]) -> dict[str, Any] | None:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None

    prompt = (
        "You are an aviation operations analyst. Given hub streaming metrics, NOAA weather, "
        "and FAA NOTAM context, output JSON only with keys: cascade_score (0-100 int), "
        "summary (1-2 sentences), factors (array of short strings).\n\n"
        f"Context:\n{json.dumps(context, default=str)}"
    )
    try:
        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "Respond with valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        text = resp.choices[0].message.content or "{}"
        data = json.loads(text)
        score = int(min(100, max(0, round(float(data.get("cascade_score", 0))))))
        return {
            "cascade_score": score,
            "summary": str(data.get("summary", "")).strip() or "LLM assessment complete.",
            "factors": list(data.get("factors") or []),
        }
    except Exception as exc:
        print(f"[agent] LLM assessment failed, using heuristic: {exc}")
        return None

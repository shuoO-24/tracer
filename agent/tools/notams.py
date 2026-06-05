"""Fetch FAA NOTAMs near a hub (optional FAA API credentials)."""

from __future__ import annotations

import os
from typing import Any

import requests

TIMEOUT = float(os.environ.get("HTTP_TIMEOUT_SEC", "15"))
NOTAM_RADIUS_NM = float(os.environ.get("NOTAM_RADIUS_NM", "50"))


def fetch_hub_notams(lat: float, lon: float) -> dict[str, Any]:
    client_id = os.environ.get("FAA_CLIENT_ID", "").strip()
    client_secret = os.environ.get("FAA_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return {
            "source": "none",
            "count": 0,
            "items": [],
            "summary": "FAA NOTAM API credentials not configured (set FAA_CLIENT_ID / FAA_CLIENT_SECRET).",
        }

    url = "https://external-api.faa.gov/notamapi/v1/notams"
    params = {
        "latitude": lat,
        "longitude": lon,
        "radius": NOTAM_RADIUS_NM,
        "pageSize": 10,
    }
    headers = {
        "client_id": client_id,
        "client_secret": client_secret,
        "Accept": "application/json",
    }
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        items = _extract_items(data)
        summary = _summarize(items)
        return {
            "source": "faa",
            "count": len(items),
            "items": items[:5],
            "summary": summary,
        }
    except requests.RequestException as exc:
        return {
            "source": "error",
            "count": 0,
            "items": [],
            "summary": f"FAA NOTAM request failed: {exc}",
        }


def _extract_items(data: dict[str, Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    raw = data.get("items") or data.get("notams") or []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        core = entry.get("properties") or entry.get("notam") or entry
        text = (
            core.get("text")
            or core.get("notamText")
            or core.get("description")
            or core.get("icaoMessage")
            or ""
        )
        text = str(text).strip().replace("\n", " ")[:280]
        if not text:
            continue
        items.append(
            {
                "id": str(core.get("notamNumber") or core.get("id") or len(items) + 1),
                "text": text,
            }
        )
    return items


def _summarize(items: list[dict[str, str]]) -> str:
    if not items:
        return "No active NOTAMs within search radius."
    runway_closures = sum(1 for i in items if "RWY" in i["text"].upper() or "RUNWAY" in i["text"].upper())
    if runway_closures:
        return f"{len(items)} NOTAM(s); {runway_closures} mention runway restrictions."
    return f"{len(items)} active NOTAM(s) near hub."

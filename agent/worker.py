#!/usr/bin/env python3
"""Poll Redis hub features and run cascade-risk agent assessments."""

from __future__ import annotations

import argparse
import os
import signal
import time
from typing import Any

import redis

from agent.scoring import assess_hub
from backend.cascade import cascade_redis_key, cascade_to_redis
from backend.features import parse_feature
from backend.hubs import HUB_BY_CODE

RUNNING = True
COOLDOWN_SEC = float(os.environ.get("CASCADE_COOLDOWN_SEC", "300"))
POLL_SEC = float(os.environ.get("AGENT_POLL_SEC", "30"))
REDIS_TTL_SEC = int(os.environ.get("CASCADE_REDIS_TTL_SEC", "3600"))
TRIGGER_LEVELS = set(os.environ.get("AGENT_TRIGGER_LEVELS", "low,medium,high").split(","))


def _stop(*_: Any) -> None:
    global RUNNING
    RUNNING = False


def _should_assess(feature: dict[str, Any], redis_client: redis.Redis, airport: str) -> bool:
    level = feature.get("risk_level", "unknown")
    if level not in TRIGGER_LEVELS:
        return False
    key = cascade_redis_key(airport)
    last_ms = redis_client.hget(key, "assessed_at_ms")
    if last_ms is None:
        return True
    try:
        elapsed = time.time() - (int(last_ms) / 1000)
    except (TypeError, ValueError):
        return True
    return elapsed >= COOLDOWN_SEC


def run_once(redis_client: redis.Redis, *, force: bool = False) -> int:
    assessed = 0
    for code, hub in HUB_BY_CODE.items():
        raw = redis_client.hgetall(f"feature:airport:{code}")
        if not raw:
            continue
        feature = parse_feature(raw, code)
        if not force and not _should_assess(feature, redis_client, code):
            continue

        print(f"[agent] assessing {code} (risk={feature.get('risk_level')})")
        result = assess_hub(code, hub, feature)
        key = cascade_redis_key(code)
        redis_client.hset(key, mapping=cascade_to_redis(result))
        redis_client.expire(key, REDIS_TTL_SEC)
        print(f"[agent] {code} cascade_score={result['cascade_score']} source={result['source']}")
        assessed += 1
    return assessed


def main() -> int:
    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    parser = argparse.ArgumentParser(description="Cascade-risk agent worker")
    parser.add_argument("--once", action="store_true", help="Run one assessment pass and exit")
    parser.add_argument("--force", action="store_true", help="Ignore cooldown and risk thresholds")
    args = parser.parse_args()

    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6380/0")
    client = redis.Redis.from_url(redis_url, decode_responses=True)
    client.ping()
    print(f"[agent] connected to Redis at {redis_url}")

    if args.once:
        n = run_once(client, force=args.force)
        print(f"[agent] done. assessed={n}")
        return 0

    print(f"[agent] polling every {POLL_SEC}s (trigger levels: {TRIGGER_LEVELS})")
    while RUNNING:
        try:
            run_once(client, force=args.force)
        except Exception as exc:
            print(f"[agent] error: {exc}")
        time.sleep(POLL_SEC)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

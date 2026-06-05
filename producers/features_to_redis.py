#!/usr/bin/env python3
"""Consume Kafka flight.features.v1 JSON records and upsert latest values to Redis."""

from __future__ import annotations

import json
import os
import signal
from dataclasses import dataclass
from typing import Any

from confluent_kafka import Consumer, KafkaException
import redis


@dataclass
class Settings:
    kafka_bootstrap: str = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    kafka_topic: str = os.environ.get("FEATURE_TOPIC", "flight.features.v1")
    kafka_group_id: str = os.environ.get("FEATURE_REDIS_GROUP_ID", "tracer-feature-redis-writer")
    redis_url: str = os.environ.get("REDIS_URL", "redis://localhost:6380/0")


RUNNING = True


def _stop(*_: Any) -> None:
    global RUNNING
    RUNNING = False


def main() -> int:
    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    settings = Settings()
    redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    redis_client.ping()

    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap,
            "group.id": settings.kafka_group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
        }
    )
    consumer.subscribe([settings.kafka_topic])

    print(
        f"Consuming {settings.kafka_topic} -> Redis at {settings.redis_url} "
        f"(group={settings.kafka_group_id})"
    )

    processed = 0
    try:
        while RUNNING:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                raise KafkaException(msg.error())

            payload = json.loads(msg.value().decode("utf-8"))
            airport = payload.get("airport_code")
            if not airport:
                continue

            key = f"feature:airport:{airport}"
            redis_client.hset(
                key,
                mapping={
                    "airport_code": airport,
                    "window_start_ms": payload.get("window_start_ms", 0),
                    "window_end_ms": payload.get("window_end_ms", 0),
                    "arrival_rate": payload.get("arrival_rate", 0),
                    "avg_velocity_mps": payload.get("avg_velocity_mps", 0),
                    "holding_pattern_pct": payload.get("holding_pattern_pct", 0),
                },
            )
            # Keep only latest-ish hot values for API reads.
            redis_client.expire(key, 60 * 60)
            processed += 1
            if processed % 50 == 0:
                print(f"processed={processed} last_airport={airport}")
    finally:
        consumer.close()
        print(f"Stopped. total_processed={processed}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

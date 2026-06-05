#!/usr/bin/env python3
"""Replay a recorded OpenSky JSON file to Kafka (for local dev without API limits)."""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from common import (
    create_avro_producer,
    flush_producer,
    iter_states,
    load_recorded_payload,
    publish_states,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Replay recorded OpenSky JSON → Kafka")
    p.add_argument(
        "file",
        type=Path,
        help="JSON file from scripts/record_opensky.py (or curl)",
    )
    p.add_argument(
        "--interval",
        type=float,
        default=float(os.environ.get("REPLAY_INTERVAL_SEC", "5")),
        help="Seconds between replay loops",
    )
    p.add_argument("--loop", action="store_true", help="Loop the file indefinitely")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if not args.file.is_file():
        raise SystemExit(f"File not found: {args.file}")

    producer, serializer = create_avro_producer()
    total = 0
    loops = 0

    while True:
        loops += 1
        payload = load_recorded_payload(args.file)
        records = list(iter_states(payload))
        sent = publish_states(producer, serializer, records)
        flush_producer(producer)
        total += sent
        print(f"loop={loops} batch_time={payload.get('time')} states={sent} total={total}")

        if not args.loop:
            break
        time.sleep(args.interval)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Poll OpenSky and publish state vectors to Kafka (Schema Registry + Avro)."""

from __future__ import annotations

import argparse
import os
import sys
import time

from common import (
    create_avro_producer,
    fetch_opensky_states,
    flush_producer,
    iter_states,
    publish_states,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="OpenSky → Kafka flight state producer")
    p.add_argument(
        "--poll-interval",
        type=float,
        default=float(os.environ.get("POLL_INTERVAL_SEC", "10")),
        help="Seconds between OpenSky polls (anonymous tier: use >=10)",
    )
    p.add_argument("--once", action="store_true", help="Fetch and publish once, then exit")
    p.add_argument("--lamin", type=float, default=None, help="Bounding box min latitude")
    p.add_argument("--lomin", type=float, default=None, help="Bounding box min longitude")
    p.add_argument("--lamax", type=float, default=None, help="Bounding box max latitude")
    p.add_argument("--lomax", type=float, default=None, help="Bounding box max longitude")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    producer, serializer = create_avro_producer()
    total = 0
    polls = 0

    print(f"Publishing to topic flight.state.v1 (poll every {args.poll_interval}s)")

    while True:
        polls += 1
        try:
            payload = fetch_opensky_states(
                lamin=args.lamin,
                lomin=args.lomin,
                lamax=args.lamax,
                lomax=args.lomax,
            )
        except Exception as exc:
            print(f"OpenSky fetch failed: {exc}", file=sys.stderr)
            if args.once:
                return 1
            time.sleep(args.poll_interval)
            continue

        records = list(iter_states(payload))
        sent = publish_states(producer, serializer, records)
        flush_producer(producer)
        total += sent
        print(f"poll={polls} batch_time={payload.get('time')} states={sent} total={total}")

        if args.once:
            break
        time.sleep(args.poll_interval)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

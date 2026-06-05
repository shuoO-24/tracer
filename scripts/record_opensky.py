#!/usr/bin/env python3
"""Record one OpenSky /states/all response to JSON for offline replay."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow importing producers/common from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "producers"))

from common import fetch_opensky_states  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("data/opensky_snapshot.json"),
        help="Output JSON path",
    )
    p.add_argument("--lamin", type=float, default=None)
    p.add_argument("--lomin", type=float, default=None)
    p.add_argument("--lamax", type=float, default=None)
    p.add_argument("--lomax", type=float, default=None)
    args = p.parse_args()

    payload = fetch_opensky_states(
        lamin=args.lamin,
        lomin=args.lomin,
        lamax=args.lamax,
        lomax=args.lomax,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2))
    n = len(payload.get("states") or [])
    print(f"Wrote {n} states to {args.output} (batch_time={payload.get('time')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

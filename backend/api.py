#!/usr/bin/env python3
"""API to expose latest airport features from Redis and live flight stream via WebSocket."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any

import redis
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.cascade import cascade_redis_key, parse_cascade
from backend.features import parse_feature
from backend.hubs import HUBS
from backend.stream_hub import StreamHub

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6380/0")
CORS_ORIGINS = os.environ.get(
    "CORS_ORIGINS",
    "http://localhost:3000,http://localhost:3001",
).split(",")

redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)


def _list_cascades() -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for key in redis_client.scan_iter("cascade:airport:*"):
        raw = redis_client.hgetall(key)
        if raw:
            results.append(parse_cascade(raw))
    results.sort(key=lambda c: c.get("cascade_score") or 0, reverse=True)
    return results


stream_hub = StreamHub(redis_client, parse_feature, parse_cascade)


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio

    loop = asyncio.get_running_loop()
    stream_hub.start(loop)
    yield
    await stream_hub.stop()


app = FastAPI(title="tracer API", version="0.4.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in CORS_ORIGINS if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    redis_client.ping()
    return {"status": "ok"}


@app.get("/hubs")
def list_hubs() -> list[dict[str, Any]]:
    return HUBS


@app.get("/features")
def list_features() -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for key in redis_client.scan_iter("feature:airport:*"):
        airport = key.rsplit(":", 1)[-1]
        raw = redis_client.hgetall(key)
        if raw:
            results.append(parse_feature(raw, airport))
    results.sort(key=lambda f: f.get("arrival_rate") or 0, reverse=True)
    return results


@app.get("/features/{airport_code}")
def get_feature(airport_code: str) -> dict[str, Any]:
    airport = airport_code.upper()
    key = f"feature:airport:{airport}"
    raw = redis_client.hgetall(key)
    if not raw:
        raise HTTPException(status_code=404, detail=f"No feature found for airport '{airport}'")
    return parse_feature(raw, airport)


@app.get("/cascade")
def list_cascades() -> list[dict[str, Any]]:
    return _list_cascades()


@app.get("/cascade/{airport_code}")
def get_cascade(airport_code: str) -> dict[str, Any]:
    airport = airport_code.upper()
    raw = redis_client.hgetall(cascade_redis_key(airport))
    if not raw:
        raise HTTPException(status_code=404, detail=f"No cascade assessment for '{airport}'")
    return parse_cascade(raw)


@app.websocket("/ws")
async def websocket_live(ws: WebSocket) -> None:
    await stream_hub.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        stream_hub.disconnect(ws)

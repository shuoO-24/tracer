"""Kafka → in-memory flight cache → WebSocket broadcasts for the live dashboard."""

from __future__ import annotations

import asyncio
import os
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from confluent_kafka import Consumer, KafkaException
from confluent_kafka.schema_registry import SchemaRegistryClient
from confluent_kafka.schema_registry.avro import AvroDeserializer
from fastapi import WebSocket

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "flight_state.avsc"
BROADCAST_INTERVAL_SEC = float(os.environ.get("WS_BROADCAST_INTERVAL_SEC", "0.25"))
FEATURES_POLL_SEC = float(os.environ.get("WS_FEATURES_POLL_SEC", "2.0"))


def _flight_payload(record: dict[str, Any]) -> dict[str, Any] | None:
    lon, lat = record.get("longitude"), record.get("latitude")
    if lon is None or lat is None:
        return None
    return {
        "icao24": record.get("icao24", ""),
        "callsign": (record.get("callsign") or "").strip() or None,
        "lon": float(lon),
        "lat": float(lat),
        "velocity": record.get("velocity"),
        "on_ground": bool(record.get("on_ground", False)),
        "true_track": record.get("true_track"),
        "baro_altitude": record.get("baro_altitude"),
    }


class StreamHub:
    def __init__(self, redis_client: Any, parse_feature: Any, parse_cascade: Any) -> None:
        self._redis = redis_client
        self._parse_feature = parse_feature
        self._parse_cascade = parse_cascade
        self._clients: set[WebSocket] = set()
        self._lock = threading.Lock()
        self._flights: dict[str, dict[str, Any]] = {}
        self._features: list[dict[str, Any]] = []
        self._cascades: list[dict[str, Any]] = []
        self._message_times: deque[float] = deque(maxlen=5000)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._broadcast_task: asyncio.Task[None] | None = None
        self._running = False

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        if os.environ.get("STREAM_DISABLE") == "1":
            return
        self._loop = loop
        self._running = True
        threading.Thread(target=self._kafka_loop, name="tracer-flight-kafka", daemon=True).start()
        threading.Thread(target=self._features_loop, name="tracer-features-redis", daemon=True).start()
        self._broadcast_task = loop.create_task(self._broadcast_loop())

    async def stop(self) -> None:
        self._running = False
        if self._broadcast_task:
            self._broadcast_task.cancel()
            try:
                await self._broadcast_task
            except asyncio.CancelledError:
                pass

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)
        await ws.send_json(self.snapshot())

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    def _events_per_sec(self) -> int:
        now = time.monotonic()
        cutoff = now - 1.0
        while self._message_times and self._message_times[0] < cutoff:
            self._message_times.popleft()
        return len(self._message_times)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            flights = list(self._flights.values())
            features = list(self._features)
            cascades = list(self._cascades)
        return {
            "type": "snapshot",
            "ts": int(time.time() * 1000),
            "events_per_sec": self._events_per_sec(),
            "flight_count": len(flights),
            "flights": flights,
            "features": features,
            "cascades": cascades,
        }

    def _record_message(self) -> None:
        self._message_times.append(time.monotonic())

    def _refresh_features(self) -> None:
        feature_results: list[dict[str, Any]] = []
        cascade_results: list[dict[str, Any]] = []
        for key in self._redis.scan_iter("feature:airport:*"):
            airport = key.rsplit(":", 1)[-1]
            raw = self._redis.hgetall(key)
            if raw:
                feature_results.append(self._parse_feature(raw, airport))
        for key in self._redis.scan_iter("cascade:airport:*"):
            raw = self._redis.hgetall(key)
            if raw:
                cascade_results.append(self._parse_cascade(raw))
        feature_results.sort(key=lambda f: f.get("arrival_rate") or 0, reverse=True)
        cascade_results.sort(key=lambda c: c.get("cascade_score") or 0, reverse=True)
        with self._lock:
            self._features = feature_results
            self._cascades = cascade_results

    def _kafka_loop(self) -> None:
        bootstrap = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        registry_url = os.environ.get("SCHEMA_REGISTRY_URL", "http://localhost:8081")
        topic = os.environ.get("STATE_TOPIC", "flight.state.v1")
        group_id = os.environ.get("API_FLIGHT_GROUP_ID", "tracer-api-flight-stream")

        registry = SchemaRegistryClient({"url": registry_url})
        deserializer = AvroDeserializer(registry, SCHEMA_PATH.read_text())

        consumer = Consumer(
            {
                "bootstrap.servers": bootstrap,
                "group.id": group_id,
                "auto.offset.reset": "latest",
                "enable.auto.commit": True,
            }
        )
        consumer.subscribe([topic])
        print(f"[stream] consuming {topic} (group={group_id}) for WebSocket clients")

        try:
            while self._running:
                msg = consumer.poll(0.5)
                if msg is None:
                    continue
                if msg.error():
                    raise KafkaException(msg.error())
                record = deserializer(msg.value(), None)
                if not isinstance(record, dict):
                    continue
                flight = _flight_payload(record)
                if not flight or not flight["icao24"]:
                    continue
                with self._lock:
                    self._flights[flight["icao24"]] = flight
                self._record_message()
        finally:
            consumer.close()

    def _features_loop(self) -> None:
        while self._running:
            try:
                self._refresh_features()
            except Exception as exc:
                print(f"[stream] features refresh failed: {exc}")
            time.sleep(FEATURES_POLL_SEC)

    async def _broadcast_loop(self) -> None:
        while self._running:
            await asyncio.sleep(BROADCAST_INTERVAL_SEC)
            if not self._clients:
                continue
            payload = self.snapshot()
            dead: list[WebSocket] = []
            for ws in list(self._clients):
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self._clients.discard(ws)

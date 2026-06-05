"""Shared Kafka + OpenSky helpers for tracer producers."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Iterator

from confluent_kafka import Producer
from confluent_kafka.schema_registry import SchemaRegistryClient
from confluent_kafka.schema_registry.avro import AvroSerializer
from confluent_kafka.serialization import MessageField, SerializationContext

TOPIC = "flight.state.v1"
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "flight_state.avsc"

# OpenSky state vector field indices (https://openskynetwork.github.io/opensky-api/rest.html)
IDX_ICAO24 = 0
IDX_CALLSIGN = 1
IDX_ORIGIN_COUNTRY = 2
IDX_TIME_POSITION = 3
IDX_LAST_CONTACT = 4
IDX_LONGITUDE = 5
IDX_LATITUDE = 6
IDX_BARO_ALTITUDE = 7
IDX_ON_GROUND = 8
IDX_VELOCITY = 9
IDX_TRUE_TRACK = 10
IDX_VERTICAL_RATE = 11
# index 12 = sensors (skipped for schema simplicity)
IDX_GEO_ALTITUDE = 13
IDX_SQUAWK = 14
IDX_SPI = 15
IDX_POSITION_SOURCE = 16


def _get(row: list[Any], index: int) -> Any:
    if index >= len(row):
        return None
    return row[index]


def _strip_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def state_to_record(batch_time: int, row: list[Any], ingested_at_ms: int | None = None) -> dict[str, Any]:
    """Map a raw OpenSky state array to our Avro FlightState dict."""
    return {
        "batch_time": batch_time,
        "icao24": str(_get(row, IDX_ICAO24) or "").lower(),
        "callsign": _strip_optional_str(_get(row, IDX_CALLSIGN)),
        "origin_country": _strip_optional_str(_get(row, IDX_ORIGIN_COUNTRY)),
        "time_position": _get(row, IDX_TIME_POSITION),
        "last_contact": _get(row, IDX_LAST_CONTACT),
        "longitude": _get(row, IDX_LONGITUDE),
        "latitude": _get(row, IDX_LATITUDE),
        "baro_altitude": _get(row, IDX_BARO_ALTITUDE),
        "on_ground": bool(_get(row, IDX_ON_GROUND)),
        "velocity": _get(row, IDX_VELOCITY),
        "true_track": _get(row, IDX_TRUE_TRACK),
        "vertical_rate": _get(row, IDX_VERTICAL_RATE),
        "geo_altitude": _get(row, IDX_GEO_ALTITUDE),
        "squawk": _strip_optional_str(_get(row, IDX_SQUAWK)),
        "spi": bool(_get(row, IDX_SPI)),
        "position_source": _get(row, IDX_POSITION_SOURCE),
        "ingested_at": ingested_at_ms if ingested_at_ms is not None else int(time.time() * 1000),
    }


def iter_states(payload: dict[str, Any]) -> Iterator[dict[str, Any]]:
    batch_time = int(payload["time"])
    for row in payload.get("states") or []:
        if not row or not row[IDX_ICAO24]:
            continue
        yield state_to_record(batch_time, row)


def load_schema() -> str:
    return SCHEMA_PATH.read_text()


def create_avro_producer() -> tuple[Producer, AvroSerializer]:
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    registry_url = os.environ.get("SCHEMA_REGISTRY_URL", "http://localhost:8081")

    registry = SchemaRegistryClient({"url": registry_url})
    serializer = AvroSerializer(
        registry,
        load_schema(),
        lambda obj, ctx: obj,
    )
    producer = Producer(
        {
            "bootstrap.servers": bootstrap,
            "client.id": "tracer-producer",
            "acks": "all",
            "enable.idempotence": True,
            "max.in.flight.requests.per.connection": 5,
        }
    )
    return producer, serializer


def delivery_report(err, msg) -> None:
    if err is not None:
        print(f"Delivery failed: {err}")


def publish_states(
    producer: Producer,
    serializer: AvroSerializer,
    states: list[dict[str, Any]],
) -> int:
    ctx = SerializationContext(TOPIC, MessageField.VALUE)
    sent = 0
    for record in states:
        if not record["icao24"]:
            continue
        value = serializer(record, ctx)
        producer.produce(
            TOPIC,
            key=record["icao24"].encode("utf-8"),
            value=value,
            on_delivery=delivery_report,
        )
        sent += 1
    producer.poll(0)
    return sent


def flush_producer(producer: Producer) -> None:
    remaining = producer.flush(30)
    if remaining > 0:
        raise RuntimeError(f"{remaining} messages still in queue after flush")


def fetch_opensky_states(
    *,
    lamin: float | None = None,
    lomin: float | None = None,
    lamax: float | None = None,
    lomax: float | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    import requests

    base = os.environ.get("OPENSKY_API_URL", "https://opensky-network.org/api/states/all")
    params: dict[str, float] = {}
    if all(v is not None for v in (lamin, lomin, lamax, lomax)):
        params = {"lamin": lamin, "lomin": lomin, "lamax": lamax, "lomax": lomax}

    auth = None
    user = os.environ.get("OPENSKY_USERNAME")
    password = os.environ.get("OPENSKY_PASSWORD")
    if user and password:
        auth = (user, password)

    client_id = os.environ.get("OPENSKY_CLIENT_ID")
    client_secret = os.environ.get("OPENSKY_CLIENT_SECRET")
    headers: dict[str, str] = {}
    if client_id and client_secret:
        token_url = os.environ.get(
            "OPENSKY_TOKEN_URL",
            "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token",
        )
        token_resp = requests.post(
            token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            },
            timeout=timeout,
        )
        token_resp.raise_for_status()
        headers["Authorization"] = f"Bearer {token_resp.json()['access_token']}"

    resp = requests.get(base, params=params or None, auth=auth, headers=headers, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def load_recorded_payload(path: Path) -> dict[str, Any]:
    with path.open() as f:
        return json.load(f)

# tracer

Real-time global flight tracking with cascade-risk prediction. See [plan.md](./plan.md) for the full vision.

**Current status: Weekend 4 (complete)** — streaming pipeline + live dashboard + cascade-risk agent (NOAA weather, FAA NOTAMs, heuristic/LLM scoring).

## Quick start

### 1. Start infrastructure

```bash
docker compose up -d
```

This starts:

- **Kafka** (KRaft, no Zookeeper) on `localhost:9092`
- **Schema Registry** on `http://localhost:8081`
- **Redis** on `localhost:6380` (container `6379`)
- Topic **`flight.state.v1`** (6 partitions, keyed by `icao24`)

### 2. Python environment

```bash
make venv
source .venv/bin/activate
cp .env.example .env   # optional OpenSky credentials
```

### 3. Produce flight data

**Live** (respect OpenSky rate limits — use `--poll-interval 10` or higher for anonymous access):

```bash
cd producers && python opensky_producer.py --once
```

**Offline replay** (recommended for local dev):

```bash
# Record one snapshot (needs network)
python scripts/record_opensky.py -o data/opensky_snapshot.json

# Loop replay into Kafka
cd producers && python replay_producer.py ../data/opensky_snapshot.json --loop
```

### 4. Verify messages

```bash
make consume
```

Avro payloads are binary; for decoded inspection use the [Schema Registry REST API](http://localhost:8081/subjects) or a small consumer with `AvroDeserializer`.

### 5. Run the Flink feature job scaffold

```bash
make flink-build
make flink-run
```

This job reads `flight.state.v1` and emits JSON feature snapshots to `flight.features.v1` every minute using a 5-minute sliding window:

- `arrival_rate` (events/window per airport bucket)
- `avg_velocity_mps`
- `holding_pattern_pct` (current proxy based on `on_ground`)

Inspect output:

```bash
make consume-features
```

### 6. Write latest features to Redis (hot store)

Run a sink worker that consumes `flight.features.v1` and upserts latest airport snapshots into Redis:

```bash
make redis-writer
```

Inspect one airport key:

```bash
make redis-read
```

Redis key format: `feature:airport:<CODE>` (example: `feature:airport:SFO`).

### 7. Serve features over HTTP + WebSocket

Run the backend API (REST + live `/ws` stream from Kafka flight states):

```bash
make api
```

Test endpoints:

```bash
make api-health
make api-feature
```

Routes:

- `GET /healthz`
- `GET /hubs`
- `GET /features`
- `GET /features/{airport_code}` (example: `/features/SFO`)
- `WS /ws` — JSON snapshots ~4×/sec: `flights`, `features`, `cascades`, `events_per_sec`
- `GET /cascade` — latest agent assessments per hub
- `GET /cascade/{airport_code}` — example: `/cascade/SFO`

### 8. Run the cascade-risk agent

When hub congestion features are in Redis, the agent fetches **NOAA weather** and optional **FAA NOTAMs**, then writes a cascade score + explanation:

```bash
make agent          # continuous worker (polls Redis)
make agent-once     # one pass, all hubs with features (--force)
make api-cascade    # inspect assessments
```

Redis key: `cascade:airport:<CODE>`. Set `OPENAI_API_KEY` for LLM synthesis; otherwise uses heuristic scoring.

### 9. Launch the web dashboard

```bash
cp web/.env.local.example web/.env.local
# Add your Mapbox token to web/.env.local

make web-install
make web-dev
```

Open [http://localhost:3000](http://localhost:3000) (or **3001** if 3000 is busy). The map shows **live aircraft dots** (deck.gl) plus color-coded hub markers. Click a hub for Flink metrics and **agent cascade assessment** in the sidebar. **Agent alerts** appear for hubs with score ≥ 40.

Keep these running in separate terminals:

```bash
make replay          # flight.state.v1
make flink-run       # flight.features.v1
make redis-writer    # features → Redis
make api             # REST + WebSocket
make agent           # cascade-risk assessments
make web-dev         # dashboard
```

> **Node note:** Next.js 14+ requires Node >= 18.17. The project pins Next 13 for compatibility with older Node versions. For best results, use Node 20+ (`nvm use` in `web/`).

## Project layout

```text
tracer/
├── docker-compose.yml      # Kafka + Schema Registry
├── schemas/
│   └── flight_state.avsc   # Avro schema (FlightState)
├── producers/
│   ├── common.py           # OpenSky mapping + Kafka Avro helpers
│   ├── features_to_redis.py# Kafka JSON features -> Redis hash sink
│   ├── opensky_producer.py # Live poller
│   └── replay_producer.py  # File replay for offline dev
├── flink-job/              # Flink streaming feature job (Java)
├── agent/
│   ├── worker.py           # Polls Redis → runs agent assessments
│   ├── scoring.py          # Heuristic + optional OpenAI LLM
│   └── tools/              # NOAA weather, FAA NOTAM fetchers
├── backend/
│   ├── api.py              # FastAPI: REST + WebSocket /ws
│   ├── cascade.py          # Cascade assessment Redis helpers
│   └── stream_hub.py       # Kafka flight consumer → WS broadcast
├── web/                    # Next.js + Mapbox + deck.gl flight layer
├── scripts/
│   └── record_opensky.py   # Save one API response to data/
└── plan.md                 # 6-weekend roadmap
```

## Roadmap (from plan)

| Weekend | Goal |
| -------- | ---- |
| **1** ✅ | Kafka + Schema Registry + OpenSky producer |
| **2** ✅ | Flink streaming features + Redis hot store |
| **3** ✅ | Next.js + Mapbox + deck.gl + WebSocket live flights |
| **4** ✅ | Cascade agent (NOAA + NOTAMs + cascade score) |
| 5 | React Flow cascade graph UI |
| 6 | Demo video + blog post |

## OpenSky notes

- [REST API docs](https://openskynetwork.github.io/opensky-api/rest.html)
- Anonymous requests are rate-limited; use **`--poll-interval 10`** minimum.
- Set `OPENSKY_USERNAME` / `OPENSKY_PASSWORD` or OAuth2 client credentials in `.env` for higher limits.
- Bounding box example (US West): `--lamin 32 --lomin -125 --lamax 42 --lomax -114`

## License

TBD

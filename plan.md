# Project: `tracer` — Live Flight Cascade-Risk Prediction

**One-line pitch**: *"Real-time global flight tracking dashboard that predicts delay cascade risk using LLM agents and streaming ML features. Ingests the 50K/min OpenSky firehose, predicts cascading hub failures, and visually maps the blast radius."*

**Why this project works**: 
- **Fullstack Wow**: Visualizing global real-time flight data is universally compelling. 
- **Agentic Streaming**: Agents dynamically assess cascading impact based on streaming weather, NOTAMs (Notices to Airmen), and live traffic data.
- **ML Use Case**: Time-series prediction on live streams (predicting if delay A causes delays B, C, and D).
- **AI Infra Recruiter Fit**: It answers the question, *"Can you build a high-throughput, low-latency streaming pipeline that serves an ML/Agentic backend and visualizes it beautifully?"*

---

## 🏗️ Architecture

```text
 ┌──────────────┐      ┌─────────────┐
 │ OpenSky API  │      │ NOAA Weather│
 │ (Live ADS-B) │      │ (Live GFS)  │
 └──────┬───────┘      └──────┬──────┘
        │                     │
        ▼                     ▼
 ┌─────────────────────────────────────────┐
 │          Kafka Ingestion Layer          │ (Exactly-once, partitioned by Airport/Flight)
 └────────────────────┬────────────────────┘
                      │
                      ▼
 ┌─────────────────────────────────────────┐
 │          Flink Stream Processor         │
 │ - Joins ADS-B tracks with weather       │
 │ - Calculates: airport congestion,       │
 │   time-to-gate, velocity anomalies      │
 └────────────────────┬────────────────────┘
                      │
           ┌──────────┴───────────┐
           ▼                      ▼
 ┌──────────────────┐    ┌──────────────────┐
 │ ML Feature Store │    │ LLM Agent Worker │
 │ (Iceberg/Redis)  │    │ - Reads NOTAMs   │
 │                  │    │ - Scores cascade │
 │                  │    │   risk (Chain of │
 │                  │    │   Thought)       │
 └──────────────────┘    └──────────────────┘
           │                      │
           ▼                      ▼
 ┌─────────────────────────────────────────┐
 │         Go / Node.js WebSocket Backend  │
 └────────────────────┬────────────────────┘
                      │
                      ▼
 ┌─────────────────────────────────────────┐
 │         Next.js + Mapbox GL Frontend    │
 │ - Live WebGL glowing flight paths       │
 │ - Click a flight -> see cascade graph   │
 │ - Agent analysis sidebar                │
 └─────────────────────────────────────────┘
```

---

## 🎯 The Killer Demo (90-second video script)

1. **[0:00-0:15]** Screen opens on a dark-mode 3D globe (Mapbox). Thousands of glowing dots (flights) are moving in real-time over the US. A live ticker shows "Ingesting 850 events/sec via Kafka."
2. **[0:15-0:30]** You zoom into Chicago (SFO). The airport icon pulses yellow. A sidebar pops out: *"Agent Alert: SFO Ground Stop Issued."*
3. **[0:30-0:50]** You click on a specific United flight inbound to SFO. The map highlights its path, but also draws red connecting lines to 4 *other* flights departing SFO later that day. 
4. **[0:50-1:10]** The sidebar displays the ML/Agent analysis: *"Prediction: 85% chance of 2+ hour delay cascade. ML Features: SFO arrival density +90th percentile. Agent reasoning: FAA NOTAM indicates runway closure; incoming aircraft is scheduled for 3 subsequent legs today."*
5. **[1:10-1:30]** Time-lapse mode: You slide a timeline scrubber back 4 hours to replay a historical storm in real-time. The system predicts the cascade 45 minutes before the flights are officially marked delayed on FlightAware.

---

## 🛠️ Stack & Your Existing Skills

| Component | Tech | How it reuses your Affirm experience |
| :--- | :--- | :--- |
| **Ingestion** | Kafka + Schema Registry | Schema-enforced Protobufs for flight/weather events |
| **Processing** | Flink (Kotlin/Java) | Complex event processing (CEP) and windowing |
| **Feature Store** | Iceberg + Redis | Your `DynamicIcebergSink` logic to store historical tracks |
| **Backend** | Go (or Kotlin) + WebSockets | High-concurrency state management |
| **Frontend** | Next.js, React Flow, Mapbox GL | (Net-new skill) Modern fullstack visual craft |
| **AI/Agents** | Python + OpenAI/Anthropic APIs | (Net-new skill) Tool-calling for NOTAM lookup |

---

## 📅 6-Weekend Execution Plan

**Weekend 1: The Pipeline (Your comfort zone)**
* Set up Docker Compose (Kafka, Schema Registry, Zookeeper/Kraft).
* Write a Python/Go producer that connects to the OpenSky Network REST API (it's free) and pushes state vectors to Kafka.
* Enforce schemas using Confluent Schema Registry.

**Weekend 2: The Flink Features**
* Write Flink jobs to consume the raw flight data.
* Calculate streaming features over 5-minute sliding windows: *Airport Arrival Rate*, *Average Holding Pattern Time*, *Velocity Drops*.
* Sink these aggregated features to Redis (hot) and Iceberg (cold).

**Weekend 3: The Fullstack Base**
* Stand up a Next.js app with Mapbox GL (use `react-map-gl` or `deck.gl`).
* Build a Go/Node backend that subscribes to the Kafka processed topic and broadcasts to the frontend via WebSockets.
* Get the glowing dots moving on the screen in real-time.

**Weekend 4: The ML/Agent Logic**
* Build a Python service that listens for flights entering "high congestion" zones.
* Give an LLM agent tools to fetch FAA NOTAMs (public API) and current weather (NOAA API).
* Have the agent combine the Flink features + external data to generate a "Cascade Risk Score" and a short text explanation.

**Weekend 5: The Cascade Graph UI**
* In the frontend, when a user clicks a high-risk flight, fetch its future itinerary (you can simulate connecting flights if real airline itinerary data is too hard to scrape).
* Render a node-based graph (using React Flow) showing the blast radius of the delay.
* Display the Agent's text explanation in a sleek sidebar.

**Weekend 6: Polish & Launch**
* Record the 90-second demo video.
* Write a comprehensive README focusing on the architecture and data volumes.
* Publish a blog post titled: *"Predicting Flight Delay Cascades with Streaming Agents (Kafka + Flink + LLMs)"*.

---

## ⚠️ Known Risks & Workarounds

1. **Mapbox/WebGL Performance**: Rendering 10,000 live updating dots can lag the browser. 
   * *Fix*: Use `deck.gl`'s `ScatterplotLayer` or `IconLayer`, which is designed exactly for large-scale WebGL data visualization.
2. **Airline Itinerary Data**: OpenSky gives you live planes, but not "where is this plane scheduled to go *next*."
   * *Fix*: Don't pay for expensive flight APIs. Synthesize the connecting flight data for the demo based on standard hub-and-spoke models (e.g., if a plane lands in SFO, fake 3 outbound connections). State clearly in the README that connections are synthesized for the demo but the real-time processing architecture is real.
3. **OpenSky Rate Limits**: The free tier has limits.
   * *Fix*: Record a 1-hour session of raw JSON output to a local file, and build a "replay producer" that loops over the file. This lets you develop locally without hitting the API.

---

## 📝 Resume Bullet (Post-Launch)

> Built **`tracer`**, an open-source real-time flight cascade-risk predictor (Next.js + Mapbox GL + Flink + Kafka). Ingests global ADS-B telemetry (~50K events/min), joining streaming congestion features with LLM-agent analysis of live FAA NOTAMs to predict downstream delay cascades. Visualizes high-throughput data via a real-time WebGL dashboard with sub-second WebSocket updates. [github.com/shuoli/tracer] · [demo video]

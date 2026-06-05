"use client";

import { useCallback, useEffect, useState } from "react";
import { DashboardShell } from "@/components/DashboardShell";
import { HubGridView } from "@/components/HubGridView";
import { HubMapView } from "@/components/HubMapView";
import { AirportFeature, CascadeAssessment, Hub, fetchCascades, fetchFeatures, fetchHubs } from "@/lib/api";
import { FlightPoint, connectTracerStream } from "@/lib/ws";

const MAPBOX_TOKEN = (process.env.NEXT_PUBLIC_MAPBOX_TOKEN ?? "").trim();
const POLL_MS = 10000;

export default function Dashboard() {
  const [hubs, setHubs] = useState<Hub[]>([]);
  const [features, setFeatures] = useState<AirportFeature[]>([]);
  const [cascades, setCascades] = useState<CascadeAssessment[]>([]);
  const [flights, setFlights] = useState<FlightPoint[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [eventsPerSec, setEventsPerSec] = useState(0);
  const [streamConnected, setStreamConnected] = useState(false);

  const applyFeatures = useCallback((featureData: AirportFeature[]) => {
    setFeatures(featureData);
    const totalRate = featureData.reduce((s, f) => s + (f.arrival_rate ?? 0), 0);
    setEventsPerSec(Math.round(totalRate / 300));
  }, []);

  const loadHttp = useCallback(async () => {
    try {
      const [hubData, featureData, cascadeData] = await Promise.all([
        fetchHubs(),
        fetchFeatures(),
        fetchCascades(),
      ]);
      setHubs(hubData);
      applyFeatures(featureData);
      setCascades(cascadeData);
      setLastUpdate(new Date());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load data");
    }
  }, [applyFeatures]);

  useEffect(() => {
    loadHttp();
    const id = setInterval(loadHttp, POLL_MS);
    return () => clearInterval(id);
  }, [loadHttp]);

  useEffect(() => {
    return connectTracerStream(
      (msg) => {
        setFlights(msg.flights);
        applyFeatures(msg.features);
        if (msg.cascades) setCascades(msg.cascades);
        if (msg.events_per_sec > 0) {
          setEventsPerSec(msg.events_per_sec);
        }
        setLastUpdate(new Date());
        setError(null);
      },
      setStreamConnected
    );
  }, [applyFeatures]);

  const mapBanner = !MAPBOX_TOKEN ? (
    <div className="pointer-events-auto absolute left-1/2 top-16 z-20 max-w-xl -translate-x-1/2 rounded-lg border border-tracer-warn/40 bg-tracer-panel/95 px-4 py-2 text-center text-xs text-slate-300 backdrop-blur">
      <span className="text-tracer-warn">Dev mode:</span> no Mapbox token — using grid map. Add{" "}
      <code className="text-tracer-accent">NEXT_PUBLIC_MAPBOX_TOKEN</code> to{" "}
      <code className="text-tracer-accent">web/.env.local</code> and restart{" "}
      <code>make web-dev</code>.{" "}
      <a
        href="https://account.mapbox.com/access-tokens/"
        target="_blank"
        rel="noreferrer"
        className="text-tracer-accent underline"
      >
        Get a free token
      </a>
    </div>
  ) : null;

  return (
    <DashboardShell
      hubs={hubs}
      features={features}
      cascades={cascades}
      selected={selected}
      onSelect={setSelected}
      lastUpdate={lastUpdate}
      eventsPerSec={eventsPerSec}
      flightCount={flights.length}
      streamConnected={streamConnected}
      error={error}
      mapBanner={mapBanner}
    >
      {MAPBOX_TOKEN ? (
        <HubMapView
          token={MAPBOX_TOKEN}
          hubs={hubs}
          features={features}
          flights={flights}
          selected={selected}
          onSelect={setSelected}
        />
      ) : (
        <HubGridView
          hubs={hubs}
          features={features}
          flights={flights}
          selected={selected}
          onSelect={setSelected}
        />
      )}
    </DashboardShell>
  );
}

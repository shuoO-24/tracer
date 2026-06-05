"use client";

import {
  AirportFeature,
  CascadeAssessment,
  cascadeColor,
  cascadeLabel,
  riskColor,
  riskLabel,
} from "@/lib/api";
import type { Hub } from "@/lib/api";

type Props = {
  hubs: Hub[];
  features: AirportFeature[];
  cascades: CascadeAssessment[];
  selected: string | null;
  onSelect: (code: string | null) => void;
  lastUpdate: Date | null;
  eventsPerSec: number;
  flightCount: number;
  streamConnected: boolean;
  error: string | null;
  mapBanner?: React.ReactNode;
  children: React.ReactNode;
};

export function DashboardShell({
  hubs,
  features,
  cascades,
  selected,
  onSelect,
  lastUpdate,
  eventsPerSec,
  flightCount,
  streamConnected,
  error,
  mapBanner,
  children,
}: Props) {
  const featureMap = new Map(features.map((f) => [f.airport_code, f]));
  const cascadeMap = new Map(cascades.map((c) => [c.airport_code, c]));
  const selectedFeature = selected ? featureMap.get(selected) : null;
  const selectedCascade = selected ? cascadeMap.get(selected) : null;
  const selectedHub = hubs.find((h) => h.code === selected);
  const alerts = cascades.filter((c) => c.cascade_score >= 40);

  return (
    <div className="relative h-screen w-screen overflow-hidden bg-tracer-bg">
      {mapBanner}
      {children}

      <header className="pointer-events-none absolute left-0 right-0 top-0 z-10 flex items-start justify-between p-4">
        <div className="pointer-events-auto rounded-xl border border-tracer-border bg-tracer-panel/90 px-5 py-3 backdrop-blur">
          <h1 className="text-lg font-semibold tracking-wide text-tracer-accent">tracer</h1>
          <p className="text-xs text-slate-400">Live cascade-risk dashboard</p>
        </div>
        <div className="pointer-events-auto rounded-xl border border-tracer-border bg-tracer-panel/90 px-4 py-2 font-mono text-xs backdrop-blur">
          <div className="flex items-center gap-2">
            <span
              className={`inline-block h-2 w-2 rounded-full ${streamConnected ? "animate-pulse bg-tracer-ok" : "bg-slate-500"}`}
            />
            <span>
              {streamConnected ? "Live" : "Polling"} · ~{eventsPerSec} events/sec
            </span>
          </div>
          <div className="mt-1 text-slate-500">
            {flightCount} aircraft
            {lastUpdate ? ` · updated ${lastUpdate.toLocaleTimeString()}` : ""}
          </div>
        </div>
      </header>

      <aside className="absolute bottom-4 right-4 top-20 z-10 w-80 overflow-y-auto rounded-xl border border-tracer-border bg-tracer-panel/95 backdrop-blur">
        {error && (
          <div className="border-b border-tracer-danger/30 bg-tracer-danger/10 p-4 text-sm text-tracer-danger">
            {error}
            <div className="mt-1 text-xs text-slate-400">Is the API running? (make api)</div>
          </div>
        )}
        {selectedFeature && selectedHub ? (
          <div className="p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-2xl font-bold">{selectedHub.code}</h2>
                <p className="text-sm text-slate-400">{selectedHub.name}</p>
              </div>
              <span
                className="rounded-full px-3 py-1 text-xs font-medium"
                style={{
                  backgroundColor: `${riskColor(selectedFeature.risk_level)}22`,
                  color: riskColor(selectedFeature.risk_level),
                }}
              >
                {riskLabel(selectedFeature.risk_level)}
              </span>
            </div>

            {selectedCascade ? (
              <div
                className="mb-4 rounded-lg border p-4"
                style={{
                  borderColor: `${cascadeColor(selectedCascade.cascade_score)}44`,
                  backgroundColor: `${cascadeColor(selectedCascade.cascade_score)}11`,
                }}
              >
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Agent assessment
                  </span>
                  <span
                    className="font-mono text-lg font-bold"
                    style={{ color: cascadeColor(selectedCascade.cascade_score) }}
                  >
                    {selectedCascade.cascade_score}
                  </span>
                </div>
                <p className="text-sm leading-relaxed text-slate-200">{selectedCascade.summary}</p>
                <p className="mt-2 text-xs text-slate-500">
                  {cascadeLabel(selectedCascade.cascade_score)} · via {selectedCascade.source}
                </p>
                {selectedCascade.factors?.length > 0 && (
                  <ul className="mt-3 space-y-1 border-t border-tracer-border/50 pt-3 text-xs text-slate-400">
                    {selectedCascade.factors.map((f) => (
                      <li key={f}>• {f}</li>
                    ))}
                  </ul>
                )}
                <div className="mt-3 space-y-1 text-xs text-slate-500">
                  <p>
                    <span className="text-slate-400">Weather:</span> {selectedCascade.weather_summary}
                  </p>
                  <p>
                    <span className="text-slate-400">NOTAMs:</span> {selectedCascade.notam_summary}
                  </p>
                </div>
              </div>
            ) : (
              <div className="mb-4 rounded-lg border border-tracer-border bg-black/20 p-3 text-xs text-slate-500">
                No agent assessment yet. Run <code className="text-tracer-accent">make agent</code> when hub
                congestion is medium or high.
              </div>
            )}

            <div className="space-y-3">
              <Metric label="Arrival rate" value={String(selectedFeature.arrival_rate)} unit="/ 5min window" />
              <Metric label="Avg velocity" value={selectedFeature.avg_velocity_mps.toFixed(1)} unit="m/s" />
              <Metric label="Ground ops" value={selectedFeature.holding_pattern_pct.toFixed(1)} unit="% on ground" />
            </div>
            <div className="mt-5 rounded-lg border border-tracer-border bg-black/20 p-3 text-xs text-slate-400">
              Window: {new Date(selectedFeature.window_start_ms).toLocaleTimeString()} –{" "}
              {new Date(selectedFeature.window_end_ms).toLocaleTimeString()}
            </div>
          </div>
        ) : (
          <div className="p-5">
            {alerts.length > 0 && (
              <div className="mb-4">
                <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-tracer-warn">
                  Agent alerts
                </h2>
                <ul className="space-y-2">
                  {alerts.map((c) => (
                    <li key={c.airport_code}>
                      <button
                        type="button"
                        onClick={() => onSelect(c.airport_code)}
                        className="flex w-full items-start gap-2 rounded-lg border border-tracer-warn/30 bg-tracer-warn/5 px-3 py-2 text-left transition hover:border-tracer-warn/50"
                      >
                        <span
                          className="mt-0.5 font-mono text-sm font-bold"
                          style={{ color: cascadeColor(c.cascade_score) }}
                        >
                          {c.cascade_score}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="font-mono font-semibold text-white">{c.airport_code}</span>
                          <span className="mt-0.5 block truncate text-xs text-slate-400">{c.summary}</span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-500">Active hubs</h2>
            {features.length === 0 ? (
              <div className="space-y-2 text-sm text-slate-400">
                <p>Waiting for feature data. Run these in separate terminals:</p>
                <ol className="list-decimal space-y-1 pl-4 font-mono text-xs text-slate-500">
                  <li>make replay</li>
                  <li>make flink-run</li>
                  <li>make redis-writer</li>
                  <li>make api</li>
                  <li>make agent</li>
                </ol>
                <p className="text-xs">Then: make redis-backfill or make pipeline-check</p>
              </div>
            ) : (
              <ul className="space-y-2">
                {features.map((f) => {
                  const cascade = cascadeMap.get(f.airport_code);
                  return (
                  <li key={f.airport_code}>
                    <button
                      type="button"
                      onClick={() => onSelect(f.airport_code)}
                      className="flex w-full items-center justify-between rounded-lg border border-tracer-border bg-black/20 px-3 py-2 text-left transition hover:border-tracer-accent/50"
                    >
                      <span className="font-mono font-semibold">{f.airport_code}</span>
                      <span className="flex items-center gap-2 text-xs">
                        {cascade && (
                          <span style={{ color: cascadeColor(cascade.cascade_score) }}>
                            {cascade.cascade_score}
                          </span>
                        )}
                        <span style={{ color: riskColor(f.risk_level) }}>{f.arrival_rate} evt</span>
                      </span>
                    </button>
                  </li>
                  );
                })}
              </ul>
            )}
          </div>
        )}
      </aside>

      <div className="absolute bottom-4 left-4 z-10 rounded-xl border border-tracer-border bg-tracer-panel/90 px-4 py-3 text-xs backdrop-blur">
        <div className="mb-2 font-semibold text-slate-400">Risk level</div>
        <div className="flex gap-4">
          {(["low", "medium", "high"] as const).map((level) => (
            <span key={level} className="flex items-center gap-1.5">
              <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: riskColor(level) }} />
              {level}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

function Metric({ label, value, unit }: { label: string; value: string; unit: string }) {
  return (
    <div className="rounded-lg border border-tracer-border bg-black/20 px-4 py-3">
      <div className="text-xs uppercase tracking-wider text-slate-500">{label}</div>
      <div className="mt-1 flex items-baseline gap-2">
        <span className="font-mono text-2xl font-semibold text-white">{value}</span>
        <span className="text-xs text-slate-500">{unit}</span>
      </div>
    </div>
  );
}

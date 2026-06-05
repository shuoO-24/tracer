"use client";

import { AirportFeature, Hub, riskColor } from "@/lib/api";
import type { FlightPoint } from "@/lib/ws";

/** Simple US layout (percent positions) when Mapbox token is not set. */
const US_POSITIONS: Record<string, { left: string; top: string }> = {
  SEA: { left: "12%", top: "8%" },
  SFO: { left: "6%", top: "38%" },
  LAX: { left: "10%", top: "52%" },
  DEN: { left: "38%", top: "38%" },
  DFW: { left: "48%", top: "58%" },
  ORD: { left: "62%", top: "28%" },
  ATL: { left: "68%", top: "52%" },
  JFK: { left: "82%", top: "22%" },
};

/** Map lat/lon into the dev grid (rough US bounding box). */
function projectFlight(f: FlightPoint): { left: string; top: string } {
  const left = ((f.lon + 125) / 60) * 100;
  const top = ((50 - f.lat) / 25) * 100;
  return {
    left: `${Math.min(96, Math.max(4, left))}%`,
    top: `${Math.min(92, Math.max(6, top))}%`,
  };
}

type Props = {
  hubs: Hub[];
  features: AirportFeature[];
  flights: FlightPoint[];
  selected: string | null;
  onSelect: (code: string) => void;
};

function markerSize(rate: number): number {
  return Math.min(56, Math.max(28, 20 + rate / 25));
}

export function HubGridView({ hubs, features, flights, selected, onSelect }: Props) {
  const featureMap = new Map(features.map((f) => [f.airport_code, f]));

  return (
    <div className="absolute inset-0 bg-gradient-to-b from-slate-900 via-tracer-bg to-slate-950">
      <div
        className="absolute inset-0 opacity-20"
        style={{
          backgroundImage:
            "radial-gradient(circle at 50% 50%, #38bdf822 0%, transparent 50%), linear-gradient(#1f2937 1px, transparent 1px), linear-gradient(90deg, #1f2937 1px, transparent 1px)",
          backgroundSize: "100% 100%, 48px 48px, 48px 48px",
        }}
      />
      <p className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 text-center text-sm text-slate-600">
        US hub overview (dev mode — no Mapbox)
      </p>

      {flights.map((f) => {
        const pos = projectFlight(f);
        const color = f.on_ground ? "#94a3b8" : "#67e8f9";
        return (
          <span
            key={f.icao24}
            className="flight-dot pointer-events-none absolute h-1.5 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full"
            style={{ left: pos.left, top: pos.top, backgroundColor: color, boxShadow: `0 0 6px ${color}` }}
          />
        );
      })}

      {hubs.map((hub) => {
        const pos = US_POSITIONS[hub.code] ?? { left: "50%", top: "50%" };
        const feature = featureMap.get(hub.code);
        const level = feature?.risk_level ?? "unknown";
        const color = riskColor(level);
        const size = feature ? markerSize(feature.arrival_rate) : 28;
        const isSelected = selected === hub.code;

        return (
          <button
            key={hub.code}
            type="button"
            onClick={() => onSelect(hub.code)}
            className="absolute -translate-x-1/2 -translate-y-1/2 transition-transform hover:scale-110"
            style={{ left: pos.left, top: pos.top, width: size, height: size }}
          >
            <span
              className="block h-full w-full rounded-full border-2"
              style={{
                backgroundColor: `${color}44`,
                borderColor: color,
                boxShadow: isSelected ? `0 0 28px ${color}` : `0 0 14px ${color}88`,
              }}
            />
            <span className="absolute left-1/2 top-full mt-1 -translate-x-1/2 whitespace-nowrap rounded bg-black/80 px-2 py-0.5 font-mono text-xs text-white">
              {hub.code}
            </span>
          </button>
        );
      })}
    </div>
  );
}

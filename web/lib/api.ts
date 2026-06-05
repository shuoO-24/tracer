export type RiskLevel = "low" | "medium" | "high" | "unknown";

export type Hub = {
  code: string;
  name: string;
  lat: number;
  lon: number;
};

export type AirportFeature = {
  airport_code: string;
  window_start_ms: number;
  window_end_ms: number;
  arrival_rate: number;
  avg_velocity_mps: number;
  holding_pattern_pct: number;
  risk_level: RiskLevel;
};

export type CascadeAssessment = {
  airport_code: string;
  cascade_score: number;
  summary: string;
  factors: string[];
  weather_summary: string;
  notam_summary: string;
  risk_level: RiskLevel;
  arrival_rate: number;
  holding_pattern_pct: number;
  assessed_at_ms: number;
  source: "heuristic" | "llm" | string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** Used when API is old or unreachable — matches backend HUBS. */
export const FALLBACK_HUBS: Hub[] = [
  { code: "SFO", name: "San Francisco", lat: 37.6213, lon: -122.3790 },
  { code: "LAX", name: "Los Angeles", lat: 33.9416, lon: -118.4085 },
  { code: "SEA", name: "Seattle", lat: 47.4502, lon: -122.3088 },
  { code: "DEN", name: "Denver", lat: 39.8561, lon: -104.6737 },
  { code: "ORD", name: "Chicago O'Hare", lat: 41.9742, lon: -87.9073 },
  { code: "JFK", name: "New York JFK", lat: 40.6413, lon: -73.7781 },
  { code: "ATL", name: "Atlanta", lat: 33.6407, lon: -84.4277 },
  { code: "DFW", name: "Dallas/Fort Worth", lat: 32.8998, lon: -97.0403 },
];

const HUB_CODES = FALLBACK_HUBS.map((h) => h.code);

export async function fetchHubs(): Promise<Hub[]> {
  try {
    const res = await fetch(`${API_BASE}/hubs`, { cache: "no-store" });
    if (res.ok) return res.json();
  } catch {
    /* fall through */
  }
  return FALLBACK_HUBS;
}

export async function fetchFeatures(): Promise<AirportFeature[]> {
  try {
    const res = await fetch(`${API_BASE}/features`, { cache: "no-store" });
    if (res.ok) return res.json();
  } catch {
    /* fall through */
  }

  // Older API or empty Redis: try per-airport endpoint
  const results: AirportFeature[] = [];
  await Promise.all(
    HUB_CODES.map(async (code) => {
      try {
        const res = await fetch(`${API_BASE}/features/${code}`, { cache: "no-store" });
        if (res.ok) results.push(await res.json());
      } catch {
        /* skip */
      }
    })
  );
  return results.sort((a, b) => (b.arrival_rate ?? 0) - (a.arrival_rate ?? 0));
}

export async function fetchCascades(): Promise<CascadeAssessment[]> {
  try {
    const res = await fetch(`${API_BASE}/cascade`, { cache: "no-store" });
    if (res.ok) return res.json();
  } catch {
    /* fall through */
  }
  return [];
}

export function cascadeColor(score: number): string {
  if (score >= 70) return "#ef4444";
  if (score >= 40) return "#fbbf24";
  return "#22c55e";
}

export function cascadeLabel(score: number): string {
  if (score >= 70) return "High cascade risk";
  if (score >= 40) return "Elevated cascade risk";
  return "Low cascade risk";
}

export function riskColor(level: RiskLevel): string {
  switch (level) {
    case "high":
      return "#ef4444";
    case "medium":
      return "#fbbf24";
    case "low":
      return "#22c55e";
    default:
      return "#64748b";
  }
}

export function riskLabel(level: RiskLevel): string {
  switch (level) {
    case "high":
      return "High cascade risk";
    case "medium":
      return "Elevated congestion";
    case "low":
      return "Normal operations";
    default:
      return "No data";
  }
}

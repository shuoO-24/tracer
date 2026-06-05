import type { AirportFeature, CascadeAssessment } from "./api";

export type FlightPoint = {
  icao24: string;
  callsign: string | null;
  lon: number;
  lat: number;
  velocity: number | null;
  on_ground: boolean;
  true_track: number | null;
  baro_altitude?: number | null;
};

export type StreamSnapshot = {
  type: "snapshot";
  ts: number;
  events_per_sec: number;
  flight_count: number;
  flights: FlightPoint[];
  features: AirportFeature[];
  cascades?: CascadeAssessment[];
};

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function wsUrl(): string {
  const explicit = process.env.NEXT_PUBLIC_WS_URL?.trim();
  if (explicit) return explicit;
  return API_BASE.replace(/^http/, "ws") + "/ws";
}

export function connectTracerStream(
  onMessage: (msg: StreamSnapshot) => void,
  onStatus: (connected: boolean) => void
): () => void {
  let closed = false;
  let socket: WebSocket | null = null;
  let retryTimer: ReturnType<typeof setTimeout> | null = null;

  const connect = () => {
    if (closed) return;
    socket = new WebSocket(wsUrl());
    socket.onopen = () => onStatus(true);
    socket.onclose = () => {
      onStatus(false);
      if (!closed) retryTimer = setTimeout(connect, 2000);
    };
    socket.onerror = () => socket?.close();
    socket.onmessage = (ev) => {
      try {
        onMessage(JSON.parse(ev.data) as StreamSnapshot);
      } catch {
        /* ignore malformed */
      }
    };
  };

  connect();

  return () => {
    closed = true;
    if (retryTimer) clearTimeout(retryTimer);
    socket?.close();
  };
}

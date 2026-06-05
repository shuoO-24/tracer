"use client";

import MapGL, { Marker, NavigationControl } from "react-map-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import { AirportFeature, Hub, riskColor } from "@/lib/api";
import type { FlightPoint } from "@/lib/ws";
import { FlightDeckOverlay } from "./FlightDeckOverlay";

type Props = {
  token: string;
  hubs: Hub[];
  features: AirportFeature[];
  flights: FlightPoint[];
  selected: string | null;
  onSelect: (code: string) => void;
};

function markerSize(rate: number): number {
  return Math.min(48, Math.max(20, 16 + rate / 30));
}

export function HubMapView({ token, hubs, features, flights, selected, onSelect }: Props) {
  const featureMap = new Map(features.map((f) => [f.airport_code, f]));

  return (
    <MapGL
      mapboxAccessToken={token}
      initialViewState={{ longitude: -98, latitude: 39, zoom: 3.5 }}
      mapStyle="mapbox://styles/mapbox/dark-v11"
      style={{ width: "100%", height: "100%" }}
    >
      <NavigationControl position="top-left" />
      <FlightDeckOverlay flights={flights} />
      {hubs.map((hub) => {
        const feature = featureMap.get(hub.code);
        const level = feature?.risk_level ?? "unknown";
        const color = riskColor(level);
        const size = feature ? markerSize(feature.arrival_rate) : 16;
        const isSelected = selected === hub.code;

        return (
          <Marker
            key={hub.code}
            longitude={hub.lon}
            latitude={hub.lat}
            anchor="center"
            onClick={(e) => {
              e.originalEvent.stopPropagation();
              onSelect(hub.code);
            }}
          >
            <div className="relative cursor-pointer" style={{ width: size, height: size }}>
              {level === "high" && (
                <span
                  className="hub-pulse absolute inset-0 rounded-full"
                  style={{ backgroundColor: color, opacity: 0.35 }}
                />
              )}
              <span
                className="absolute inset-0 rounded-full border-2 shadow-lg transition-transform hover:scale-110"
                style={{
                  backgroundColor: `${color}33`,
                  borderColor: color,
                  boxShadow: isSelected ? `0 0 24px ${color}` : `0 0 12px ${color}88`,
                  transform: isSelected ? "scale(1.2)" : undefined,
                }}
              />
              <span className="absolute left-1/2 top-full mt-1 -translate-x-1/2 whitespace-nowrap rounded bg-black/70 px-1.5 py-0.5 font-mono text-[10px] text-white">
                {hub.code}
              </span>
            </div>
          </Marker>
        );
      })}
    </MapGL>
  );
}

"use client";

import { MapboxOverlay } from "@deck.gl/mapbox";
import { ScatterplotLayer } from "@deck.gl/layers";
import { useControl } from "react-map-gl";
import type { FlightPoint } from "@/lib/ws";

type Props = {
  flights: FlightPoint[];
};

function flightColor(f: FlightPoint): [number, number, number, number] {
  if (f.on_ground) return [148, 163, 184, 200];
  const v = f.velocity ?? 0;
  if (v < 80) return [56, 189, 248, 220];
  if (v < 200) return [34, 211, 238, 230];
  return [103, 232, 249, 240];
}

function DeckOverlay({ flights }: Props) {
  const overlay = useControl<MapboxOverlay>(() => new MapboxOverlay({ interleaved: true }));

  const layer = new ScatterplotLayer<FlightPoint>({
    id: "flights",
    data: flights,
    pickable: true,
    radiusUnits: "pixels",
    getPosition: (d) => [d.lon, d.lat],
    getRadius: (d) => (d.on_ground ? 4 : 6),
    getFillColor: flightColor,
    updateTriggers: {
      getPosition: flights,
      getFillColor: flights,
    },
  });

  overlay.setProps({ layers: [layer] });
  return null;
}

export function FlightDeckOverlay(props: Props) {
  return <DeckOverlay {...props} />;
}

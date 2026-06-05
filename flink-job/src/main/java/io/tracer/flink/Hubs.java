package io.tracer.flink;

import java.util.List;

public final class Hubs {
    private Hubs() {}

    public record Hub(String code, double lat, double lon) {}

    private static final List<Hub> MAJOR_HUBS = List.of(
        new Hub("SFO", 37.6213, -122.3790),
        new Hub("LAX", 33.9416, -118.4085),
        new Hub("SEA", 47.4502, -122.3088),
        new Hub("DEN", 39.8561, -104.6737),
        new Hub("ORD", 41.9742, -87.9073),
        new Hub("JFK", 40.6413, -73.7781),
        new Hub("ATL", 33.6407, -84.4277),
        new Hub("DFW", 32.8998, -97.0403)
    );

    public static String nearestHub(double lat, double lon) {
        Hub best = null;
        double bestDist = Double.MAX_VALUE;
        for (Hub hub : MAJOR_HUBS) {
            double d = distanceKm(lat, lon, hub.lat(), hub.lon());
            if (d < bestDist) {
                bestDist = d;
                best = hub;
            }
        }
        return best == null ? "UNK" : best.code();
    }

    private static double distanceKm(double lat1, double lon1, double lat2, double lon2) {
        double dLat = Math.toRadians(lat2 - lat1);
        double dLon = Math.toRadians(lon2 - lon1);
        double a = Math.sin(dLat / 2) * Math.sin(dLat / 2)
            + Math.cos(Math.toRadians(lat1)) * Math.cos(Math.toRadians(lat2))
            * Math.sin(dLon / 2) * Math.sin(dLon / 2);
        return 2 * 6371.0 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }
}

package io.tracer.flink;

import java.io.Serializable;

public class AirportFeature implements Serializable {
    public String airportCode;
    public long windowStartMs;
    public long windowEndMs;
    public long arrivalRate;
    public double avgVelocity;
    public double holdingPatternPct;

    public AirportFeature() {}

    public String toJson() {
        return "{"
            + "\"airport_code\":\"" + airportCode + "\","
            + "\"window_start_ms\":" + windowStartMs + ","
            + "\"window_end_ms\":" + windowEndMs + ","
            + "\"arrival_rate\":" + arrivalRate + ","
            + "\"avg_velocity_mps\":" + String.format("%.2f", avgVelocity) + ","
            + "\"holding_pattern_pct\":" + String.format("%.2f", holdingPatternPct)
            + "}";
    }
}

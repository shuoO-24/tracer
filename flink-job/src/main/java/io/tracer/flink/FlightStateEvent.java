package io.tracer.flink;

import java.io.Serializable;

public class FlightStateEvent implements Serializable {
    public String icao24;
    public long batchTime;
    public Double latitude;
    public Double longitude;
    public Double velocity;
    public boolean onGround;
    public String airportCode;

    public FlightStateEvent() {}
}

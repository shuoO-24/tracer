package io.tracer.flink;

import java.io.IOException;
import java.io.InputStream;
import java.time.Duration;
import java.util.Properties;
import org.apache.avro.Schema;
import org.apache.avro.generic.GenericRecord;
import org.apache.flink.api.common.eventtime.WatermarkStrategy;
import org.apache.flink.api.common.functions.MapFunction;
import org.apache.flink.api.common.serialization.SimpleStringSchema;
import org.apache.flink.api.java.utils.ParameterTool;
import org.apache.flink.connector.kafka.sink.KafkaRecordSerializationSchema;
import org.apache.flink.connector.kafka.sink.KafkaSink;
import org.apache.flink.connector.kafka.source.KafkaSource;
import org.apache.flink.connector.kafka.source.enumerator.initializer.OffsetsInitializer;
import org.apache.flink.formats.avro.registry.confluent.ConfluentRegistryAvroDeserializationSchema;
import org.apache.flink.streaming.api.datastream.DataStream;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.functions.windowing.ProcessWindowFunction;
import org.apache.flink.streaming.api.windowing.assigners.SlidingProcessingTimeWindows;
import org.apache.flink.streaming.api.windowing.time.Time;
import org.apache.flink.streaming.api.windowing.windows.TimeWindow;
import org.apache.flink.util.Collector;

public class FlightFeatureJob {
    public static void main(String[] args) throws Exception {
        ParameterTool params = ParameterTool.fromArgs(args);
        String bootstrap = params.get("bootstrap.servers", "localhost:9092");
        String schemaRegistry = params.get("schema.registry.url", "http://localhost:8081");
        String inputTopic = params.get("input.topic", "flight.state.v1");
        String outputTopic = params.get("output.topic", "flight.features.v1");

        StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
        env.getConfig().setGlobalJobParameters(params);
        env.enableCheckpointing(30_000L);

        KafkaSource<GenericRecord> source = KafkaSource.<GenericRecord>builder()
            .setBootstrapServers(bootstrap)
            .setTopics(inputTopic)
            .setGroupId("tracer-flink-feature-job")
            .setStartingOffsets(OffsetsInitializer.latest())
            .setValueOnlyDeserializer(
                ConfluentRegistryAvroDeserializationSchema.forGeneric(loadFlightStateSchema(), schemaRegistry)
            )
            .setProperties(new Properties())
            .build();

        DataStream<FlightStateEvent> events = env.fromSource(
                source,
                WatermarkStrategy.<GenericRecord>forBoundedOutOfOrderness(Duration.ofSeconds(5)),
                "flight-state-source"
            )
            .map(new RecordToEventMapper())
            .filter(event -> event.latitude != null && event.longitude != null && event.airportCode != null);

        DataStream<String> features = events
            .keyBy(event -> event.airportCode)
            .window(SlidingProcessingTimeWindows.of(Time.minutes(5), Time.minutes(1)))
            .process(new FeatureWindowFn())
            .map(AirportFeature::toJson);

        KafkaSink<String> sink = KafkaSink.<String>builder()
            .setBootstrapServers(bootstrap)
            .setRecordSerializer(
                KafkaRecordSerializationSchema.builder()
                    .setTopic(outputTopic)
                    .setValueSerializationSchema(new SimpleStringSchema())
                    .build()
            )
            .build();

        features.sinkTo(sink).name("feature-sink");
        env.execute("tracer-flight-features");
    }

    private static Schema loadFlightStateSchema() {
        try (InputStream in = FlightFeatureJob.class.getClassLoader().getResourceAsStream("flight_state.avsc")) {
            if (in == null) {
                throw new IllegalStateException("flight_state.avsc not found in resources");
            }
            return new Schema.Parser().parse(in);
        } catch (IOException e) {
            throw new RuntimeException("Failed to load flight_state.avsc", e);
        }
    }

    static class RecordToEventMapper implements MapFunction<GenericRecord, FlightStateEvent> {
        @Override
        public FlightStateEvent map(GenericRecord record) {
            FlightStateEvent event = new FlightStateEvent();
            event.icao24 = str(record.get("icao24"));
            event.batchTime = longVal(record.get("batch_time"), 0L);
            event.latitude = dbl(record.get("latitude"));
            event.longitude = dbl(record.get("longitude"));
            event.velocity = dbl(record.get("velocity"));
            event.onGround = bool(record.get("on_ground"));
            if (event.latitude != null && event.longitude != null) {
                event.airportCode = Hubs.nearestHub(event.latitude, event.longitude);
            }
            return event;
        }

        private static String str(Object value) {
            return value == null ? null : value.toString().trim();
        }

        private static Double dbl(Object value) {
            if (value == null) {
                return null;
            }
            if (value instanceof Number number) {
                return number.doubleValue();
            }
            return null;
        }

        private static long longVal(Object value, long fallback) {
            if (value instanceof Number number) {
                return number.longValue();
            }
            return fallback;
        }

        private static boolean bool(Object value) {
            return value instanceof Boolean b && b;
        }
    }

    static class FeatureWindowFn extends ProcessWindowFunction<FlightStateEvent, AirportFeature, String, TimeWindow> {
        @Override
        public void process(
            String airportCode,
            Context context,
            Iterable<FlightStateEvent> elements,
            Collector<AirportFeature> out
        ) {
            long count = 0;
            long onGroundCount = 0;
            double velocitySum = 0.0;
            long velocityCount = 0;
            for (FlightStateEvent event : elements) {
                count++;
                if (event.onGround) {
                    onGroundCount++;
                }
                if (event.velocity != null) {
                    velocitySum += event.velocity;
                    velocityCount++;
                }
            }

            if (count == 0) {
                return;
            }

            AirportFeature feature = new AirportFeature();
            feature.airportCode = airportCode;
            feature.windowStartMs = context.window().getStart();
            feature.windowEndMs = context.window().getEnd();
            feature.arrivalRate = count;
            feature.avgVelocity = velocityCount > 0 ? (velocitySum / velocityCount) : 0.0;
            feature.holdingPatternPct = (100.0 * onGroundCount) / count;
            out.collect(feature);
        }
    }
}

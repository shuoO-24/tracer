.PHONY: up down logs venv producer record replay consume consume-features flink-build flink-run topics-init redis-writer redis-read api api-health api-feature agent agent-once web-install web-dev

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f broker schema-registry redis

venv:
	python3 -m venv .venv
	.venv/bin/pip install -r producers/requirements.txt

producer:
	cd producers && ../.venv/bin/python opensky_producer.py

record:
	.venv/bin/python scripts/record_opensky.py -o data/opensky_snapshot.json

replay:
	cd producers && ../.venv/bin/python replay_producer.py ../data/opensky_snapshot.json --loop

consume:
	docker exec tracer-broker kafka-console-consumer \
		--bootstrap-server localhost:9092 \
		--topic flight.state.v1 \
		--from-beginning \
		--max-messages 3 \
		--property print.key=true

consume-features:
	docker exec tracer-broker kafka-console-consumer \
		--bootstrap-server localhost:9092 \
		--topic flight.features.v1 \
		--from-beginning \
		--max-messages 5 \
		--timeout-ms 10000

flink-build:
	if command -v mvn >/dev/null 2>&1; then \
		cd flink-job && mvn -q -DskipTests package; \
	else \
		docker run --rm \
			-v "$(PWD)/flink-job:/app" \
			-w /app \
			maven:3.9.8-eclipse-temurin-17 \
			mvn -q -DskipTests package; \
	fi

flink-run:
	cd flink-job && java -jar target/flink-job-0.1.0.jar \
		--bootstrap.servers localhost:9092 \
		--schema.registry.url http://localhost:8081 \
		--input.topic flight.state.v1 \
		--output.topic flight.features.v1

topics-init:
	docker exec tracer-broker kafka-topics --bootstrap-server localhost:9092 --create --if-not-exists --topic flight.state.v1 --partitions 6 --replication-factor 1
	docker exec tracer-broker kafka-topics --bootstrap-server localhost:9092 --create --if-not-exists --topic flight.features.v1 --partitions 6 --replication-factor 1

redis-writer:
	cd producers && ../.venv/bin/python features_to_redis.py

redis-backfill:
	cd producers && ../.venv/bin/python features_to_redis.py & sleep 12; pkill -f "python features_to_redis.py" 2>/dev/null || true

pipeline-check:
	@echo "=== API ===" && curl -sS http://localhost:8000/healthz || echo "API not running (make api)"
	@echo "=== /features ===" && curl -sS http://localhost:8000/features | head -c 200 || true
	@echo "" && echo "=== Redis keys ===" && docker exec tracer-redis redis-cli --scan --pattern 'feature:airport:*'
	@echo "=== Kafka feature offsets ===" && docker exec tracer-broker kafka-run-class kafka.tools.GetOffsetShell --broker-list localhost:9092 --topic flight.features.v1 --time -1

redis-read:
	docker exec tracer-redis redis-cli HGETALL feature:airport:SFO

api:
	PYTHONPATH=. .venv/bin/uvicorn backend.api:app --host 0.0.0.0 --port 8000 --reload

api-health:
	curl -sS http://localhost:8000/healthz

api-feature:
	curl -sS http://localhost:8000/features/SFO

agent:
	PYTHONPATH=. .venv/bin/python agent/worker.py

agent-once:
	PYTHONPATH=. .venv/bin/python agent/worker.py --once --force

api-cascade:
	curl -sS http://localhost:8000/cascade | head -c 500

web-install:
	cd web && npm install

web-dev:
	cd web && npm run dev

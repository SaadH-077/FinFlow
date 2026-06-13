# ADR 0001: Redpanda instead of Apache Kafka

**Status:** accepted

## Context
The platform needs a Kafka-API streaming bus, but must run comfortably on a
developer laptop alongside Airflow, Postgres, Grafana, Spark and Streamlit.

## Decision
Use Redpanda in dev-container mode as the broker.

## Consequences
- ✅ 100% Kafka-API compatible: producers/consumers use `confluent-kafka`
  unchanged — the skills and code transfer 1:1 to any Kafka deployment.
- ✅ Single binary, no ZooKeeper/KRaft quorum, ~1 GB RAM vs several for a Kafka stack.
- ✅ Built-in Prometheus endpoint and Redpanda Console for topic inspection.
- ⚠️ Not the dominant enterprise broker; mitigated because nothing in the code
  is Redpanda-specific — swapping `KAFKA_BOOTSTRAP_SERVERS` to a real Kafka
  cluster requires zero code changes.

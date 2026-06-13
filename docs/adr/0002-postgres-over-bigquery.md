# ADR 0002: PostgreSQL as the default warehouse (BigQuery optional)

**Status:** accepted

## Context
The warehouse must be free, run locally in Docker, support dbt, and handle both
high-frequency streaming upserts and analytical queries at portfolio scale.

## Decision
PostgreSQL 16 is the primary warehouse. A Terraform module provisions an
optional BigQuery-sandbox dataset (genuinely free, no credit card) to
demonstrate cloud warehousing without making the project depend on it.

## Consequences
- ✅ Zero cost, zero external dependency; `docker compose up` is the whole setup.
- ✅ Upsert semantics (`ON CONFLICT`) are first-class — essential for the
  idempotency guarantees; BigQuery streaming upserts are far more awkward.
- ✅ dbt models are ~portable: a `dbt-bigquery` target is a profile change plus
  minor SQL dialect adjustments.
- ⚠️ Postgres is row-oriented; at real production scale the gold layer would
  move to a columnar warehouse. Documented intentionally as the scaling path.

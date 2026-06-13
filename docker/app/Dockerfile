# ── Stage 1: build the React + Three.js frontend ──────────────────────────
FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json* ./
RUN npm install
COPY web/ ./
RUN npm run build

# ── Stage 2: the FastAPI service that also serves the built SPA ────────────
FROM python:3.11-slim AS app
WORKDIR /opt/finflow

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Lean dependency set: the API only needs FastAPI/uvicorn, Postgres driver, and
# requests for the optional Groq LLM layer. (No Kafka/Spark libs required here.)
RUN pip install --no-cache-dir \
    "fastapi>=0.115,<1" \
    "uvicorn[standard]>=0.30,<1" \
    "pydantic>=2.7,<3" \
    "psycopg2-binary>=2.9,<3" \
    "requests>=2.31,<3"

# Application code
COPY api/ ./api/
COPY llm/ ./llm/
COPY demo/ ./demo/
# Built frontend (FastAPI serves web/dist when present)
COPY --from=web /web/dist ./web/dist

EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.11-slim

WORKDIR /app

# librdkafka comes bundled in confluent-kafka wheels; no system deps needed.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ingestion/ ingestion/
COPY governance/ governance/

ENV PYTHONUNBUFFERED=1
# Service selects producer or consumer via docker-compose `command:`.
CMD ["python", "-m", "ingestion.streaming.consumer"]

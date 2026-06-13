"""FinFlow API — FastAPI application.

Serves the pipeline topology, live market data and an optional LLM layer to the
3D frontend, plus a WebSocket tick feed. In production it also serves the built
frontend (``web/dist``) so the whole app runs from one origin.

Run locally:   uvicorn api.main:app --reload --port 8000
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api import pipeline_meta
from api.config import REPO_ROOT, settings
from api.datasource import DataSource, get_source
from api.live import LiveFeed
from api.metrics import node_metrics

logger = logging.getLogger("finflow.api")

app = FastAPI(
    title="FinFlow API",
    version="1.0.0",
    description="Backend for the FinFlow 3D data-engineering experience.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def source() -> DataSource:
    try:
        return get_source()
    except Exception as exc:  # pragma: no cover - only if demo DB is also missing
        raise HTTPException(503, f"No data source available: {exc}") from exc


# ─────────────────────────────── Models ──────────────────────────────────
class AskRequest(BaseModel):
    question: str


class ExplainRequest(BaseModel):
    anomaly: dict[str, Any]


# ──────────────────────────────── Routes ─────────────────────────────────
@app.get("/api/health")
def health() -> dict[str, Any]:
    src = source()
    return {"status": "ok", "source": src.mode, "live": src.mode == "postgres"}


@app.get("/api/pipeline")
def pipeline() -> dict[str, Any]:
    """Static topology enriched with live per-node metrics."""
    src = source()
    topo = pipeline_meta.topology()
    metrics = node_metrics(src)
    nodes = [{**n, "metrics": metrics.get(n["metric_key"], {})} for n in topo["nodes"]]
    return {
        "nodes": nodes,
        "edges": topo["edges"],
        "tour": topo["tour"],
        "source": src.mode,
    }


@app.get("/api/symbols")
def symbols() -> dict[str, list[str]]:
    src = source()
    return {"crypto": src.crypto_symbols(), "equity": src.equity_symbols()}


@app.get("/api/candles")
def candles(
    symbol: str = Query(...),
    hours: int = Query(6, ge=1, le=72),
) -> dict[str, Any]:
    return {"symbol": symbol, "candles": source().candles(symbol, hours)}


@app.get("/api/kpis")
def kpis(symbol: str = Query(...)) -> dict[str, Any]:
    return source().kpis(symbol)


@app.get("/api/equity")
def equity(symbol: str = Query(...)) -> dict[str, Any]:
    return {"symbol": symbol, "daily": source().equity_daily(symbol)}


@app.get("/api/anomalies")
def anomalies(limit: int = Query(50, ge=1, le=500)) -> dict[str, Any]:
    return {"anomalies": source().anomalies(limit)}


@app.get("/api/dlq")
def dlq() -> dict[str, int]:
    return {"depth": source().dlq_count()}


@app.post("/api/ask")
def ask(req: AskRequest) -> dict[str, Any]:
    """Natural language → guarded SQL → results (Postgres only)."""
    src = source()
    if src.mode != "postgres":
        raise HTTPException(
            400,
            "NL→SQL runs against the live Postgres warehouse. Start the Docker "
            "stack (docker compose up -d) to enable it.",
        )
    try:
        from llm import groq_client
        from llm.nl2sql import UnsafeSQLError, question_to_sql
    except Exception as exc:  # pragma: no cover
        raise HTTPException(500, f"LLM layer unavailable: {exc}") from exc

    if not groq_client.is_configured():
        raise HTTPException(400, "Set GROQ_API_KEY (free at console.groq.com) to enable this.")
    try:
        sql = question_to_sql(req.question)
    except UnsafeSQLError as exc:
        raise HTTPException(400, f"Blocked by the SQL guard: {exc}") from exc
    except Exception as exc:
        raise HTTPException(502, f"LLM call failed: {exc}") from exc
    try:
        rows = src.run_select(sql)
    except Exception as exc:
        raise HTTPException(400, f"Query failed: {exc}") from exc
    return {"sql": sql, "rows": rows}


@app.post("/api/explain")
def explain(req: ExplainRequest) -> dict[str, str]:
    """Plain-language explanation of an anomaly (optional, needs Groq)."""
    try:
        from llm import groq_client
        from llm.explain import explain_anomaly
    except Exception as exc:  # pragma: no cover
        raise HTTPException(500, f"LLM layer unavailable: {exc}") from exc
    if not groq_client.is_configured():
        raise HTTPException(400, "Set GROQ_API_KEY (free at console.groq.com) to enable this.")
    try:
        return {"explanation": explain_anomaly(req.anomaly)}
    except Exception as exc:
        raise HTTPException(502, f"LLM call failed: {exc}") from exc


@app.websocket("/ws/ticks")
async def ws_ticks(ws: WebSocket) -> None:
    await ws.accept()
    feed = LiveFeed(source())
    try:
        await ws.send_json({"type": "hello", "source": feed.source.mode})
        async for tick in feed.stream():
            await ws.send_json({"type": "tick", **tick})
    except WebSocketDisconnect:
        return
    except Exception as exc:  # pragma: no cover
        logger.warning("tick feed closed: %s", exc)


# ─────────────────────── Serve the built frontend ─────────────────────────
# When `web/dist` exists (production / Docker), serve the SPA from this origin.
_DIST = REPO_ROOT / "web" / "dist"
if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(_DIST / "index.html")

    @app.get("/{path:path}")
    def spa(path: str) -> FileResponse:
        candidate = _DIST / path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_DIST / "index.html")  # client-side routing fallback

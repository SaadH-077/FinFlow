# The FinFlow 3D Experience

A full-stack application that turns the data pipeline into a place you can fly through.
The goal is to let a reviewer *see* the architecture — not as a static diagram, but as a
living system with data moving through it — and to inspect each stage's real metrics,
technology, and failure handling.

## Concept

- **The world is the architecture.** The 3D scene is a literal rendering of the pipeline
  graph defined in `api/pipeline_meta.py`: ingestion → Redpanda → consumer (+ DLQ) →
  quality gate → bronze → silver → gold → serving, with PySpark, the LLM layer,
  observability and governance as branches.
- **The spine rises.** The bronze→silver→gold path climbs in 3D space — a visual metaphor
  for raw data being refined into business-ready marts.
- **Hybrid navigation.** It opens with an automated cinematic tour that narrates the spine
  station by station, then hands the user free orbit controls to explore and click any node.
- **Live, not canned.** Glowing packets flow along the conduits driven by a real WebSocket
  tick feed; node panels embed live candlesticks and an anomaly feed from the gold marts.

## Architecture

```
            React + Three.js (web/)                       FastAPI (api/)
  ┌───────────────────────────────────────┐     ┌──────────────────────────────┐
  │ Canvas / react-three-fiber            │     │  /api/pipeline   topology+live│
  │   ├─ PipelineScene (nodes, flows)     │ ◄── │  /api/candles    gold OHLCV   │
  │   ├─ CameraRig (tour + orbit)         │ REST│  /api/anomalies  z-score marts│
  │   └─ Postprocessing (bloom)           │     │  /api/kpis /symbols /dlq      │
  │ HUD (DOM overlay)                     │     │  /api/ask        NL→SQL (Groq)│
  │   ├─ Intro / TourBar / NodePanel      │ ◄── │  WS /ws/ticks    live feed    │
  │   └─ CandlePanel (lightweight-charts) │  WS │                              │
  └───────────────────────────────────────┘     └───────────────┬──────────────┘
                                                                 │ auto-detect
                                                   ┌─────────────┴─────────────┐
                                                   ▼                           ▼
                                         PostgreSQL warehouse        SQLite demo DB
                                         (live pipeline)             (offline fallback)
```

## Backend (`api/`)

| File | Responsibility |
|---|---|
| `config.py` | Env-driven settings; Postgres DSN; `FINFLOW_DATA_SOURCE` (`auto`/`postgres`/`demo`). |
| `datasource.py` | Two interchangeable backends (`PostgresSource`, `DemoSource`) behind one interface; `get_source()` auto-selects. No Streamlit dependency. |
| `pipeline_meta.py` | The pipeline graph: nodes, edges, tour order, and recruiter-facing copy. |
| `metrics.py` | Live per-node headline numbers layered onto the static topology. |
| `live.py` | WebSocket tick engine — tails `bronze.trades` in Postgres mode, synthesizes a random-walk feed in demo mode. |
| `main.py` | FastAPI app: REST routes, the `/ws/ticks` WebSocket, optional Groq endpoints, and static serving of the built SPA (`web/dist`). |

The same Groq NL→SQL guard used by the Streamlit terminal backs `/api/ask` — generated SQL
passes the unit-tested read-only allowlist before it ever runs.

## Frontend (`web/`)

| Area | Files |
|---|---|
| Scene | `scene/PipelineScene.tsx`, `Nodes.tsx`, `Flows.tsx`, `CameraRig.tsx`, `Environment.tsx`, `layout.ts` |
| HUD | `hud/Hud.tsx`, `Intro.tsx`, `TourBar.tsx`, `NodePanel.tsx`, `CandlePanel.tsx`, `AnomalyFeed.tsx`, `TopBar.tsx`, `Legend.tsx` |
| State / data | `store.ts` (zustand), `live.ts` (high-frequency tick bus kept out of React), `api.ts`, `types.ts` |

High-frequency ticks update a plain module (`live.ts`) read by the render loop each frame,
so the 3D animation never thrashes React; the DOM ticker is refreshed from a buffer at a
calm cadence.

## Running

- **Docker (full platform):** `docker compose up -d --build` → http://localhost:8090
- **Local dev (hot reload):** `./scripts/dev.ps1` (or `.sh`) → http://localhost:5173
- **Local single-origin:** `./scripts/serve.ps1` (or `.sh`) → http://localhost:8000

In every mode the backend auto-detects Postgres and falls back to the bundled SQLite demo
database, so the experience is always live.

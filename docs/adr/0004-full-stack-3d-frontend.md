# ADR 0004: A full-stack 3D frontend as the headline presentation

**Status:** accepted

## Context
The Streamlit terminal (ADR 0003) is an excellent *analytics* surface, but a data
engineering portfolio lives or dies on whether a reviewer can grasp the **architecture**
quickly and remember it. A static diagram in the README is easy to skim past. We wanted a
presentation layer that (a) demonstrates full-stack capability beyond Python notebooks/apps,
and (b) makes the pipeline itself the thing the reviewer experiences.

## Decision
Build a separate full-stack application on top of the existing warehouse:

- **Backend:** FastAPI (`api/`) exposing the pipeline topology, live market data and an
  optional LLM layer over REST + a WebSocket tick feed. It reuses the existing data model and
  the unit-tested NL→SQL guard, and adds **no** new heavyweight runtime dependencies.
- **Frontend:** React + TypeScript + Three.js (react-three-fiber) rendering the pipeline as a
  navigable 3D world with a hybrid auto-tour → free-explore interaction.
- **One source of truth:** the graph and copy live in `api/pipeline_meta.py`; the frontend is
  a renderer of backend truth, not a parallel hardcoded model.
- **Graceful degradation:** the API auto-detects Postgres and falls back to the bundled
  SQLite demo DB, so the app is interactive with or without Docker.

## Alternatives considered
- **More Streamlit.** Cannot deliver cinematic 3D or real client-side interaction; it would
  also conflate the analytics terminal with the architectural narrative.
- **A pre-rendered video / GIF.** Cheap, but not interactive and not evidence of engineering.
- **Embed the 3D scene inside Streamlit.** Fights the framework; loses routing, the WebSocket
  model, and the single-origin production deployment.

## Consequences
- ✅ Demonstrates a genuine full-stack slice (typed API, WebSockets, a TS/Three.js SPA) on
  top of the data platform — a broader signal than the pipeline alone.
- ✅ The architecture becomes self-explanatory and memorable; each node carries its own
  metrics, tech and failure-handling story.
- ✅ Runs offline via the demo fallback, so the headline demo never depends on a live feed.
- ⚠️ Adds a Node/TypeScript toolchain to the repo. Contained under `web/` and built in a
  multi-stage Docker image, so the Python pipeline is unaffected.
- ⚠️ A Three.js bundle is large (~400 KB gzip). Acceptable for a portfolio hero; can be
  code-split later if needed.

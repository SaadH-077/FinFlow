# ADR 0003: Streamlit terminal instead of Apache Superset

**Status:** accepted

## Context
The project needs a visually impressive analytics UI. Candidates: Apache
Superset (BI platform) vs a custom Streamlit app.

## Decision
Build a custom Streamlit "trading terminal" (TradingView lightweight-charts +
Plotly, dark theme) and use Grafana for operational dashboards.

## Consequences
- ✅ A purpose-built terminal with live candlesticks looks dramatically better
  than default Superset charts — it is the project's hero screenshot.
- ✅ Python-native: the LLM features (anomaly explanations, guarded NL→SQL)
  embed directly in the app.
- ✅ Roughly 200 MB less RAM and one fewer heavyweight service in compose.
- ⚠️ Not a self-serve BI tool; acceptable because ad-hoc exploration is served
  by the NL→SQL tab and direct warehouse access, and ops visualization lives
  in Grafana.

"""FinFlow — trading-terminal style analytics dashboard.

Tabs: live crypto market (TradingView lightweight-charts), equity research
(Plotly), anomaly feed (with optional Groq explanations), and a guarded
natural-language → SQL explorer.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() == "true"

if DEMO_MODE:
    from dashboard import demo_db as db  # noqa: E402
else:
    from dashboard import db  # noqa: E402

st.set_page_config(page_title="FinFlow Terminal", page_icon="📈", layout="wide")

if DEMO_MODE:
    st.info(
        "🧪 **Demo mode** — showing synthetic data from `demo/seed_demo.py` "
        "(no Docker/Postgres required). Run `docker compose up -d --build` "
        "for the live pipeline.",
        icon="🧪",
    )

GREEN = "#26a69a"
RED = "#ef5350"

st.markdown(
    """
    <style>
      [data-testid="stMetric"] {
          background: #161b26; border: 1px solid #232a3b;
          border-radius: 10px; padding: 14px;
      }
      h1 { letter-spacing: 1px; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("📈 FinFlow Terminal")
st.caption("Real-time market data platform — Kafka · Airflow · dbt · Postgres · Spark")

tab_live, tab_equity, tab_anomalies, tab_ask = st.tabs(
    ["⚡ Live Market", "🏛 Equities", "🚨 Anomalies", "💬 Ask the Data"]
)

# ────────────────────────────── Live market ──────────────────────────────
with tab_live:
    st_autorefresh(interval=10_000, key="live_refresh")
    try:
        symbols = db.get_symbols()
    except Exception as exc:
        st.error(f"Warehouse not reachable: {exc}")
        symbols = []

    if not symbols:
        st.info("No trades yet — is the producer/consumer pair running? `docker compose up -d`")
    else:
        col_sym, col_win = st.columns([1, 1])
        symbol = col_sym.selectbox("Symbol", symbols, key="live_symbol")
        hours = col_win.select_slider("Window (hours)", [1, 3, 6, 12, 24], value=6)

        kpis = db.get_kpis(symbol)
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Last price", f"{kpis['last_price']:,.2f}" if kpis["last_price"] else "—")
        c2.metric(
            "1h change",
            f"{kpis['change_1h_pct']:+.2f}%" if kpis["change_1h_pct"] is not None else "—",
            delta=f"{kpis['change_1h_pct']:+.2f}%" if kpis["change_1h_pct"] is not None else None,
        )
        c3.metric("Trades (1h)", f"{kpis['trades_1h']:,}")
        c4.metric("Notional (1h)", f"${kpis['notional_1h']:,.0f}")
        c5.metric("DLQ depth", db.get_dlq_count())

        bars = db.get_minute_bars(symbol, hours)
        if bars.empty:
            st.info("No bars in the selected window yet.")
        else:
            candles = [
                {
                    "time": int(pd.Timestamp(row.minute).timestamp()),
                    "open": float(row.open),
                    "high": float(row.high),
                    "low": float(row.low),
                    "close": float(row.close),
                }
                for row in bars.itertuples()
            ]
            volumes = [
                {
                    "time": int(pd.Timestamp(row.minute).timestamp()),
                    "value": float(row.volume),
                    "color": GREEN if row.close >= row.open else RED,
                }
                for row in bars.itertuples()
            ]
            try:
                from streamlit_lightweight_charts import renderLightweightCharts

                renderLightweightCharts(
                    [
                        {
                            "chart": {
                                "height": 420,
                                "layout": {
                                    "background": {"type": "solid", "color": "#0e1117"},
                                    "textColor": "#d1d4dc",
                                },
                                "grid": {
                                    "vertLines": {"color": "#1c2333"},
                                    "horzLines": {"color": "#1c2333"},
                                },
                                "timeScale": {"timeVisible": True, "secondsVisible": False},
                            },
                            "series": [
                                {
                                    "type": "Candlestick",
                                    "data": candles,
                                    "options": {
                                        "upColor": GREEN,
                                        "downColor": RED,
                                        "wickUpColor": GREEN,
                                        "wickDownColor": RED,
                                        "borderVisible": False,
                                    },
                                },
                                {
                                    "type": "Histogram",
                                    "data": volumes,
                                    "options": {
                                        "priceScaleId": "volume",
                                        "priceFormat": {"type": "volume"},
                                    },
                                },
                            ],
                        }
                    ],
                    key=f"lwc_{symbol}_{hours}",
                )
            except Exception:
                # Plotly fallback keeps the terminal usable if the component breaks.
                fig = go.Figure(
                    go.Candlestick(
                        x=bars["minute"], open=bars["open"], high=bars["high"],
                        low=bars["low"], close=bars["close"],
                        increasing_line_color=GREEN, decreasing_line_color=RED,
                    )
                )
                fig.update_layout(
                    height=420, template="plotly_dark", margin=dict(l=10, r=10, t=10, b=10),
                    xaxis_rangeslider_visible=False,
                )
                st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────── Equities ────────────────────────────────
with tab_equity:
    try:
        eq_symbols = db.get_equity_symbols()
    except Exception as exc:
        st.error(f"Warehouse not reachable: {exc}")
        eq_symbols = []

    if not eq_symbols:
        st.info("No equity data yet — trigger the batch DAG: `airflow dags trigger finflow_batch`")
    else:
        eq_symbol = st.selectbox("Ticker", eq_symbols, key="equity_symbol")
        daily = db.get_equity_daily(eq_symbol)
        if not daily.empty:
            latest = daily.iloc[-1]
            e1, e2, e3 = st.columns(3)
            e1.metric("Close", f"{latest['close']:,.2f}")
            ret = latest.get("daily_return")
            e2.metric("Daily return", f"{ret * 100:+.2f}%" if pd.notna(ret) else "—")
            e3.metric("Volume", f"{int(latest['volume']):,}")

            fig = go.Figure()
            fig.add_trace(
                go.Candlestick(
                    x=daily["trade_date"], open=daily["open"], high=daily["high"],
                    low=daily["low"], close=daily["close"], name=eq_symbol,
                    increasing_line_color=GREEN, decreasing_line_color=RED,
                )
            )
            if daily["sma_20"].notna().any():
                fig.add_trace(go.Scatter(
                    x=daily["trade_date"], y=daily["sma_20"], name="SMA 20",
                    line=dict(color="#f0b90b", width=1),
                ))
            if daily["sma_50"].notna().any():
                fig.add_trace(go.Scatter(
                    x=daily["trade_date"], y=daily["sma_50"], name="SMA 50",
                    line=dict(color="#5e9bf2", width=1),
                ))
            fig.update_layout(
                height=480, template="plotly_dark", xaxis_rangeslider_visible=False,
                margin=dict(l=10, r=10, t=10, b=10),
                legend=dict(orientation="h", y=1.02),
            )
            st.plotly_chart(fig, use_container_width=True)

# ─────────────────────────────── Anomalies ───────────────────────────────
with tab_anomalies:
    anomalies = db.get_anomalies()
    if anomalies.empty:
        st.info("No anomalies detected yet (or dbt has not built gold.fct_anomalies).")
    else:
        st.dataframe(anomalies, use_container_width=True, height=350)
        st.divider()
        st.subheader("🤖 Explain with AI (Groq)")
        idx = st.selectbox(
            "Pick an anomaly",
            anomalies.index,
            format_func=lambda i: (
                f"{anomalies.loc[i, 'symbol']} @ {anomalies.loc[i, 'minute']} "
                f"({anomalies.loc[i, 'anomaly_type']})"
            ),
        )
        if st.button("Explain"):
            from llm.explain import explain_anomaly

            with st.spinner("Asking the model…"):
                try:
                    st.success(explain_anomaly(anomalies.loc[idx].to_dict()))
                except Exception as exc:
                    st.error(f"LLM call failed: {exc}")

# ────────────────────────────── Ask the Data ─────────────────────────────
with tab_ask:
    st.caption(
        "Natural language → SQL over the gold layer. Generated SQL passes a "
        "strict read-only guard (single SELECT, allowlisted tables) before execution."
    )
    if DEMO_MODE:
        st.warning(
            "Disabled in demo mode (the guard targets the Postgres gold schema, "
            "not the SQLite demo DB). Available against the real pipeline."
        )
    question = st.text_input(
        "Question",
        placeholder="e.g. Which symbol had the most anomalies in the last 24 hours?",
        disabled=DEMO_MODE,
    )
    if not DEMO_MODE and st.button("Run", type="primary") and question:
        from llm import groq_client
        from llm.nl2sql import UnsafeSQLError, question_to_sql

        if not groq_client.is_configured():
            st.warning("Set GROQ_API_KEY in .env to enable this tab (free key: console.groq.com).")
        else:
            try:
                with st.spinner("Generating SQL…"):
                    sql = question_to_sql(question)
                st.code(sql, language="sql")
                st.dataframe(db.query(sql), use_container_width=True)
            except UnsafeSQLError as exc:
                st.error(f"Blocked by the SQL guard: {exc}")
            except Exception as exc:
                st.error(f"Query failed: {exc}")

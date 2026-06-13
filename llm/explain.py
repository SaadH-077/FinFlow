"""LLM anomaly explanation: turn a gold.fct_anomalies row into a short,
plain-English market commentary. Optional — degrades to a static message
when Groq is not configured.
"""

from __future__ import annotations

from typing import Any

from llm import groq_client

SYSTEM_PROMPT = (
    "You are a market-data analyst. Given one detected anomaly in crypto "
    "1-minute bars, explain in 2-3 sentences what the numbers show and what "
    "typically causes such a pattern. Be factual; do not give trading advice; "
    "do not invent news events."
)


def explain_anomaly(anomaly: dict[str, Any]) -> str:
    if not groq_client.is_configured():
        return (
            "LLM explanations disabled (set GROQ_API_KEY to enable). "
            f"Detected a {anomaly.get('anomaly_type')} anomaly on "
            f"{anomaly.get('symbol')} at {anomaly.get('minute')}."
        )
    user_prompt = (
        f"Symbol: {anomaly.get('symbol')}\n"
        f"Minute: {anomaly.get('minute')}\n"
        f"Close: {anomaly.get('close')}\n"
        f"1m return: {anomaly.get('minute_return')}\n"
        f"Return z-score vs trailing 60m: {anomaly.get('return_zscore')}\n"
        f"Volume z-score vs trailing 60m: {anomaly.get('volume_zscore')}\n"
        f"Anomaly type: {anomaly.get('anomaly_type')}"
    )
    return groq_client.chat(SYSTEM_PROMPT, user_prompt)

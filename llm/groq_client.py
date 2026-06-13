"""Minimal Groq chat client (free tier, OpenAI-compatible REST API).

Uses plain requests — no SDK dependency. All LLM features in FinFlow are
optional: if GROQ_API_KEY is unset, callers degrade gracefully.
"""

from __future__ import annotations

import os

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, max=10), reraise=True)
def chat(system: str, user: str, temperature: float = 0.2, max_tokens: int = 600) -> str:
    """Single-turn chat completion. Raises RuntimeError if no API key is set."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set")
    response = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
        timeout=30,
    )
    response.raise_for_status()
    return str(response.json()["choices"][0]["message"]["content"]).strip()

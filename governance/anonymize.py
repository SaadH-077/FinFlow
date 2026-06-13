"""GDPR-aware PII handling.

Market data itself carries no PII, but any pipeline operating in the EU must
demonstrate where personal data WOULD be handled. This module is the single
chokepoint: anything leaving the bronze layer that could contain personal data
(account ids, emails, IBANs, names in free text) passes through here.

Strategy:
- detect_pii(): regex-based detection for audit/alerting.
- pseudonymize(): deterministic salted hashing — referential integrity is
  preserved (same input → same token) without storing the raw value.
- scrub_text(): masks PII patterns inside free-text fields (e.g. logs).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s\-()]{7,}\d(?!\w)")

PATTERNS: dict[str, re.Pattern[str]] = {
    "email": EMAIL_RE,
    "iban": IBAN_RE,
    "phone": PHONE_RE,
}


def detect_pii(text: str) -> dict[str, list[str]]:
    """Return all PII matches found in a text, grouped by type."""
    found: dict[str, list[str]] = {}
    for name, pattern in PATTERNS.items():
        matches = pattern.findall(text)
        if matches:
            found[name] = matches
    return found


def pseudonymize(value: str, salt: str | None = None) -> str:
    """Deterministic keyed hash: same value always maps to the same token,
    so joins still work, but the raw value is unrecoverable without the key.
    """
    key = (salt or os.environ.get("PII_HASH_KEY", "finflow-dev-key")).encode()
    digest = hmac.new(key, value.strip().lower().encode(), hashlib.sha256).hexdigest()
    return f"pii_{digest[:16]}"


def scrub_text(text: str) -> str:
    """Mask all detected PII patterns in free text (for logs, DLQ payloads)."""
    scrubbed = text
    for name, pattern in PATTERNS.items():
        scrubbed = pattern.sub(f"<{name}-redacted>", scrubbed)
    return scrubbed

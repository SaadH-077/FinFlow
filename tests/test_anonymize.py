"""Unit tests for the GDPR/PII governance layer."""

from governance.anonymize import detect_pii, pseudonymize, scrub_text


def test_detects_email_and_iban():
    text = "Contact jane.doe@example.com, IBAN DE89370400440532013000"
    found = detect_pii(text)
    assert found["email"] == ["jane.doe@example.com"]
    assert found["iban"] == ["DE89370400440532013000"]


def test_clean_text_has_no_findings():
    assert detect_pii("BTCUSDT traded at 97000.50") == {}


def test_pseudonymize_is_deterministic():
    a = pseudonymize("jane.doe@example.com", salt="k")
    b = pseudonymize("Jane.Doe@Example.com ", salt="k")  # normalized
    assert a == b
    assert a.startswith("pii_")
    assert "jane" not in a


def test_pseudonymize_differs_across_salts():
    assert pseudonymize("x@y.de", salt="k1") != pseudonymize("x@y.de", salt="k2")


def test_scrub_text_masks_all_patterns():
    text = "mail jane@example.com or call +49 170 1234567"
    scrubbed = scrub_text(text)
    assert "jane@example.com" not in scrubbed
    assert "<email-redacted>" in scrubbed
    assert "<phone-redacted>" in scrubbed

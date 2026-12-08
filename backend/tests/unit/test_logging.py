"""Tests for log content scrubbing and user-id hashing (FR-BE-10, NFR-SEC-13)."""

from __future__ import annotations

from uuid import uuid4

from app.common.logging import REDACTED, configure_logging, hash_user_id, scrub_text, scrub_value


def test_scrub_text_masks_email_bearer_and_jwt() -> None:
    fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.signature12345"
    raw = f"user alice@example.com sent Bearer secretToken99 and {fake_jwt}"
    cleaned = scrub_text(raw)
    assert "alice@example.com" not in cleaned
    assert "secretToken99" not in cleaned
    assert "signature12345" not in cleaned
    assert "[EMAIL]" in cleaned
    assert "Bearer [REDACTED]" in cleaned
    assert "[JWT]" in cleaned


def test_scrub_value_redacts_sensitive_keys_recursively() -> None:
    sentinel = "SENTINEL_PRIVATE_MEDICAL_NOTE_12345"
    payload = {
        "status": 200,
        "transcript": sentinel,
        "nested": {
            "email": "bob@example.com",
            "question": sentinel,
            "safe_count": 3,
        },
        "items": ["contact carol@example.com", {"password": "hunter2"}],
    }
    cleaned = scrub_value(payload)
    assert sentinel not in str(cleaned)
    assert "bob@example.com" not in str(cleaned)
    assert "carol@example.com" not in str(cleaned)
    assert "hunter2" not in str(cleaned)
    assert cleaned["transcript"] == REDACTED
    assert cleaned["nested"]["safe_count"] == 3


def test_hash_user_id_is_stable_and_non_reversible() -> None:
    configure_logging("INFO", "s" * 32)
    uid = uuid4()
    h1 = hash_user_id(uid)
    h2 = hash_user_id(str(uid))
    assert h1 == h2
    assert len(h1) == 16
    assert str(uid) not in h1

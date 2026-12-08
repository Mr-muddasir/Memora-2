"""Unit tests for item-location classifier (>= 35 phrasings, PRD §8.1), magic-byte audio
validation, and AI circuit breaker."""

from __future__ import annotations

import pytest

from app.ai.circuit_breaker import CircuitBreaker
from app.domain.audio_validation import validate_audio_bytes
from app.domain.errors import (
    AiUnavailableError,
    NoSpeechRecognizedError,
    PayloadTooLargeError,
    UnsupportedMediaError,
    ValidationFailedError,
)
from app.domain.item_question import classify_item_question, normalize_item_key

_ITEM_QUESTION_PHRASINGS: list[tuple[str, str]] = [
    ("Where are my keys?", "key"),
    ("where is my key", "key"),
    ("Where are my house keys?", "key"),
    ("Where did I put my car keys?", "key"),
    ("Where did I leave the front door key?", "key"),
    ("Where are my glasses?", "glasses"),
    ("Where did I put my reading glasses?", "glasses"),
    ("Have you seen my spectacles?", "glasses"),
    ("Where are my eyeglasses right now?", "glasses"),
    ("Where did I leave my sunglasses?", "glasses"),
    ("Where is my wallet?", "wallet"),
    ("Where's my purse?", "wallet"),
    ("I can't find my wallet", "wallet"),
    ("I cannot find my billfold", "wallet"),
    ("Where is my phone?", "phone"),
    ("Where did I leave my mobile phone?", "phone"),
    ("Have you seen my smartphone?", "phone"),
    ("Where can I find my cell phone?", "phone"),
    ("Help me find my phone", "phone"),
    ("Where is the remote?", "remote control"),
    ("Where did I put the TV remote?", "remote control"),
    ("Where's the remote control?", "remote control"),
    ("What did I do with the television remote?", "remote control"),
    ("Where is my medicine?", "medicine bottle"),
    ("Where are my pills?", "medicine bottle"),
    ("Where did I put my medicine bottle?", "medicine bottle"),
    ("Where can I find my pill bottle?", "medicine bottle"),
    ("Where is my inhaler?", "inhaler"),
    ("Where are my hearing aids?", "hearing aid"),
    ("Where did I leave my walking stick?", "cane"),
    ("Where is my cane?", "cane"),
    ("Where did I put my teacup?", "cup"),
    ("Where is my handbag?", "bag"),
    ("I lost my umbrella", "umbrella"),
    ("Where's my wristwatch?", "watch"),
    ("Hey Memora, where did I keep my phone charger?", "charger"),
    ("Please where can I find my slippers?", "slippers"),
    ("Do you know where my scarf is?", "scarf"),
]


@pytest.mark.parametrize(("phrasing", "expected_key"), _ITEM_QUESTION_PHRASINGS)
def test_classify_item_question_recognizes_diverse_phrasings(
    phrasing: str, expected_key: str
) -> None:
    assert len(_ITEM_QUESTION_PHRASINGS) >= 35
    match = classify_item_question(phrasing)
    assert match is not None, f"Expected item match for: {phrasing!r}"
    assert match.item_key == expected_key


@pytest.mark.parametrize(
    "non_item_query",
    [
        "What did the doctor say about my blood pressure medicine?",
        "When is my cardiology appointment?",
        "Where is the hospital clinic?",
        "Where is my doctor appointment?",
        "Remind me to take a walk after lunch",
        "Notes from December visit with Dr Lee",
        "   ",
    ],
)
def test_classify_item_question_ignores_general_or_place_queries(non_item_query: str) -> None:
    assert classify_item_question(non_item_query) is None


def test_normalize_item_key_synonyms_and_plurals() -> None:
    assert normalize_item_key("My spectacles!") == "glasses"
    assert normalize_item_key("the House Keys") == "key"
    assert normalize_item_key("batteries") == "battery"
    assert normalize_item_key("notebooks") == "notebook"


def test_validate_audio_bytes_checks_magic_bytes_and_duration() -> None:
    wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00"
    m4a_bytes = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00"
    ogg_bytes = b"OggS\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00"
    webm_bytes = b"\x1a\x45\xdf\xa3\x93\x42\x82\x88webm\x42\x87"

    assert validate_audio_bytes(wav_bytes, max_seconds=300).mime_type == "audio/wav"
    assert validate_audio_bytes(m4a_bytes, max_seconds=300).mime_type == "audio/mp4"
    assert validate_audio_bytes(ogg_bytes, max_seconds=30).mime_type == "audio/ogg"
    assert validate_audio_bytes(webm_bytes, max_seconds=30).mime_type == "audio/webm"

    # Non-audio disguised as audio rejected by magic bytes
    with pytest.raises(UnsupportedMediaError):
        validate_audio_bytes(b"%PDF-1.7 fake audio payload", max_seconds=300)

    # Empty / too short rejected
    with pytest.raises(ValidationFailedError):
        validate_audio_bytes(b"short", max_seconds=300)

    # Over-duration rejected
    with pytest.raises(PayloadTooLargeError):
        validate_audio_bytes(wav_bytes, max_seconds=30, declared_duration_s=31.0)


@pytest.mark.asyncio
async def test_circuit_breaker_opens_on_infra_errors_not_domain_errors() -> None:
    breaker = CircuitBreaker(failure_threshold=2, reset_timeout_s=60.0)

    async def _domain_err() -> str:
        raise NoSpeechRecognizedError()

    def _is_open() -> bool:
        return breaker.is_open

    # Domain errors never open the breaker
    for _ in range(3):
        with pytest.raises(NoSpeechRecognizedError):
            await breaker.call(_domain_err)
    assert _is_open() is False

    async def _crash() -> str:
        raise RuntimeError("boom")

    with pytest.raises(AiUnavailableError):
        await breaker.call(_crash)
    assert _is_open() is False
    with pytest.raises(AiUnavailableError):
        await breaker.call(_crash)
    assert _is_open() is True

    # While open, fails fast without invoking fn
    called = False

    async def _ok() -> str:
        nonlocal called
        called = True
        return "ok"

    with pytest.raises(AiUnavailableError):
        await breaker.call(_ok)
    assert called is False

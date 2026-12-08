"""Magic-byte audio validation (FR-BE-12, NFR-SEC-11, PRD §10.1, §13).

Validates uploaded voice recordings by file header magic bytes and byte size
before any AI component or storage adapter touches the payload. File extensions
from the client are never trusted.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.errors import (
    PayloadTooLargeError,
    UnsupportedMediaError,
    ValidationFailedError,
)

# Conservative upper bound: 320 kbps * max_seconds + container overhead.
_MAX_BYTES_PER_SECOND = 48_000
_MIN_AUDIO_BYTES = 12


@dataclass(frozen=True, slots=True)
class ValidatedAudio:
    extension: str
    mime_type: str


def validate_audio_bytes(
    data: bytes,
    *,
    max_seconds: int,
    declared_duration_s: float | None = None,
) -> ValidatedAudio:
    """Inspect magic bytes and enforce duration / byte-size caps.

    Raises:
        ValidationFailedError: empty or negative/over-limit declared duration.
        PayloadTooLargeError: payload exceeds byte ceiling or `max_seconds`.
        UnsupportedMediaError: magic bytes do not match a supported audio container.
    """
    if not data or len(data) < _MIN_AUDIO_BYTES:
        raise ValidationFailedError("Audio recording is empty or too short.")

    max_bytes = max(max_seconds * _MAX_BYTES_PER_SECOND, 512 * 1024)
    if len(data) > max_bytes:
        raise PayloadTooLargeError("Audio recording exceeds the maximum allowed size.")

    if declared_duration_s is not None:
        if declared_duration_s <= 0:
            raise ValidationFailedError("Recording duration must be greater than zero.")
        if declared_duration_s > max_seconds:
            raise PayloadTooLargeError(
                f"Recording exceeds the maximum duration of {max_seconds} seconds."
            )

    detected = _sniff_audio(data)
    if detected is None:
        raise UnsupportedMediaError(
            "Unsupported audio format. Please record in M4A/AAC, WAV, OGG or WebM."
        )
    return detected


_PREFIX_SIGNATURES: tuple[tuple[bytes, ValidatedAudio], ...] = (
    (b"OggS", ValidatedAudio(extension="ogg", mime_type="audio/ogg")),
    (b"\x1a\x45\xdf\xa3", ValidatedAudio(extension="webm", mime_type="audio/webm")),
    (b"ID3", ValidatedAudio(extension="mp3", mime_type="audio/mpeg")),
)


def _sniff_audio(data: bytes) -> ValidatedAudio | None:
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return ValidatedAudio(extension="wav", mime_type="audio/wav")
    if data[4:8] == b"ftyp":
        return ValidatedAudio(extension="m4a", mime_type="audio/mp4")
    for prefix, matched in _PREFIX_SIGNATURES:
        if data.startswith(prefix):
            return matched
    if data[0] == 0xFF and (data[1] & 0xF6) == 0xF0:  # noqa: PLR2004
        return ValidatedAudio(extension="aac", mime_type="audio/aac")
    if data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:  # noqa: PLR2004
        return ValidatedAudio(extension="mp3", mime_type="audio/mpeg")
    return None

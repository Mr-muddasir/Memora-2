"""SpeechService: synchronous short voice recognition for queries and place labels (M4).

Used by `/search/voice` and spoken place labels (FR-M4-02, 03, 06, PRD §10.1).
"""

from __future__ import annotations

from app.ai.interfaces import SpeechRecognizer
from app.common.logging import get_logger, hash_user_id
from app.domain.audio_validation import validate_audio_bytes
from app.domain.enums import Role
from app.domain.errors import AccessDeniedError, AiUnavailableError, NoSpeechRecognizedError
from app.domain.models import Actor
from app.domain.passage_splitter import normalize_text

_log = get_logger(__name__)


class SpeechService:
    """Validates and transcribes short English spoken input synchronously."""

    def __init__(
        self,
        *,
        recognizer: SpeechRecognizer,
        max_query_seconds: int = 30,
    ) -> None:
        """Store the Whisper speech recognizer and maximum clip duration."""
        self._recognizer = recognizer
        self._max_query_seconds = max_query_seconds

    async def recognize_short_speech(
        self,
        actor: Actor,
        *,
        audio_bytes: bytes,
        declared_duration_s: float | None = None,
    ) -> str:
        """Transcribe short spoken input (<= 30 s) for a Patient (FR-M4-02, 03, 06)."""
        # Only Patients use voice search / spoken place labels.
        if actor.role is not Role.PATIENT:
            raise AccessDeniedError()

        # Verify audio size, magic-byte format (WAV/M4A/WebM/MP3/OGG), and <= 30s duration.
        validated = validate_audio_bytes(
            audio_bytes,
            max_seconds=self._max_query_seconds,
            declared_duration_s=declared_duration_s,
        )
        try:
            # Run Whisper synchronously so the user gets text back immediately to confirm.
            result = await self._recognizer.transcribe(audio_bytes, mime_type=validated.mime_type)
        except NoSpeechRecognizedError:
            raise
        except AiUnavailableError:
            raise
        except Exception as exc:
            _log.warning(
                "short_speech_failed",
                user_hash=hash_user_id(actor.user_id),
                error_type=type(exc).__name__,
            )
            raise AiUnavailableError() from exc

        # Clean whitespace and reject empty/silent clips with a friendly error.
        cleaned = normalize_text(result.text)
        if not cleaned:
            raise NoSpeechRecognizedError()
        _log.info(
            "short_speech_recognized",
            user_hash=hash_user_id(actor.user_id),
            duration_s=round(result.duration_s, 2),
        )
        return cleaned

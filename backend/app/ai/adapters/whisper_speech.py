"""`faster-whisper` SpeechRecognizer adapter (PRD §2.1, §10.1, §14.2, FR-M4-01..05).

Loads the CTranslate2 Whisper model ONCE per process, bounds concurrent CPU
inference with a semaphore, enables VAD filtering, and raises
`NoSpeechRecognizedError` when no English speech is detected.
"""

from __future__ import annotations

import asyncio
import io
from typing import Any

from app.ai.circuit_breaker import CircuitBreaker
from app.ai.interfaces import TranscriptResult
from app.common.logging import get_logger
from app.domain.errors import NoSpeechRecognizedError

_log = get_logger(__name__)


class WhisperSpeechRecognizer:
    """Production English speech-to-text adapter backed by `faster-whisper`."""

    def __init__(
        self,
        *,
        model_name: str = "small.en",
        compute_type: str = "int8",
        max_concurrent: int = 2,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        """Configure Whisper model size, quantization, CPU concurrency cap, and breaker."""
        self._model_name = model_name
        self._compute_type = compute_type
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._breaker = breaker or CircuitBreaker()
        self._model: Any = None
        self._load_lock = asyncio.Lock()

    async def _ensure_model(self) -> Any:
        """Lazy-load the WhisperModel once per process under an async lock."""
        if self._model is not None:
            return self._model
        async with self._load_lock:
            if self._model is None:
                # Load model weights in a worker thread so the event loop stays responsive.
                self._model = await asyncio.to_thread(self._load_sync)
                _log.info("whisper_model_loaded", model=self._model_name)
        return self._model

    def _load_sync(self) -> Any:
        """Synchronous helper that initializes `faster_whisper.WhisperModel` on CPU."""
        from faster_whisper import WhisperModel  # noqa: PLC0415

        return WhisperModel(self._model_name, device="cpu", compute_type=self._compute_type)

    async def transcribe(self, audio_bytes: bytes, *, mime_type: str) -> TranscriptResult:
        """Transcribe English audio bytes using Whisper under the semaphore and circuit breaker."""
        _ = mime_type

        async def _run() -> TranscriptResult:
            model = await self._ensure_model()
            # Limit concurrent CPU-heavy transcriptions via `_semaphore`.
            async with self._semaphore:
                return await asyncio.to_thread(self._transcribe_sync, model, audio_bytes)

        return await self._breaker.call(_run)

    @staticmethod
    def _transcribe_sync(model: Any, audio_bytes: bytes) -> TranscriptResult:
        """Run Whisper with Voice Activity Detection (VAD) and join spoken segments."""
        segments, info = model.transcribe(
            io.BytesIO(audio_bytes),
            language="en",
            beam_size=3,
            vad_filter=True,
        )
        # Collect non-empty text segments; raise NoSpeechRecognizedError if audio was silent.
        parts = [str(seg.text).strip() for seg in segments if str(seg.text).strip()]
        text = " ".join(parts).strip()
        if not text:
            raise NoSpeechRecognizedError()
        duration = float(getattr(info, "duration", 0.0) or 0.0)
        return TranscriptResult(text=text, duration_s=duration)

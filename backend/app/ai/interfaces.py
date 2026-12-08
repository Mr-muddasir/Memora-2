"""Four AI component Protocol interfaces (PRD §2.1, FR-BE-07, NFR-CHG-01/02).

Services talk to AI components ONLY through these four interfaces:
- `SpeechRecognizer`
- `SemanticIndex`
- `ObjectDetector`
- `LanguageModel`
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.domain.models import TextPassage


@dataclass(frozen=True, slots=True)
class TranscriptResult:
    """Output of `SpeechRecognizer`."""

    text: str
    duration_s: float


@dataclass(frozen=True, slots=True)
class DetectedObject:
    """One item detected in a photograph (`ObjectDetector`)."""

    item_name: str
    confidence: float


@dataclass(frozen=True, slots=True)
class PassageHit:
    """One passage match returned by `SemanticIndex.search()`."""

    passage_id: UUID
    memory_id: UUID
    score: float


@dataclass(frozen=True, slots=True)
class NumberedPassage:
    """One passage passed to `LanguageModel` (`[P1]..[Pn]`), stripped of user identity."""

    label: str
    text: str
    author_role: str
    date_iso: str


@dataclass(frozen=True, slots=True)
class GroundedAnswerOutput:
    """Validated structured response from `LanguageModel` (PRD §10.3, §10.4)."""

    answer: str
    used_labels: tuple[str, ...]
    insufficient: bool


class SpeechRecognizer(Protocol):
    async def transcribe(self, audio_bytes: bytes, *, mime_type: str) -> TranscriptResult:
        """Convert English audio bytes into text. Raise if no speech or unavailable."""
        ...


class SemanticIndex(Protocol):
    async def index_passages(
        self,
        owner_id: UUID,
        memory_id: UUID,
        passages: Sequence[TextPassage],
    ) -> None:
        """Replace all index entries for `(owner_id, memory_id)` idempotently."""
        ...

    async def search(
        self,
        owner_id: UUID,
        query: str,
        *,
        top_k: int = 10,
        min_score: float = 0.35,
        allowed_memory_ids: frozenset[UUID] | None = None,
    ) -> list[PassageHit]:
        """Search ONLY `owner_id`'s passages; never crosses owners (FR-M5-05)."""
        ...

    async def delete_for_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        """Remove all index entries of one memory (FR-M5-02)."""
        ...

    async def delete_for_owner(self, owner_id: UUID) -> None:
        """Remove all index entries owned by `owner_id` (FR-BE-11)."""
        ...


class ObjectDetector(Protocol):
    async def detect(self, image_bytes: bytes) -> list[DetectedObject]:
        """Detect household items in `image_bytes` above configured confidence."""
        ...


class LanguageModel(Protocol):
    async def answer(
        self,
        question: str,
        passages: Sequence[NumberedPassage],
    ) -> GroundedAnswerOutput:
        """Create a simple-language grounded answer using ONLY `passages`."""
        ...

    async def summarize(self, passage: NumberedPassage) -> GroundedAnswerOutput:
        """Summarize one consultation record in simple language (FR-M5-19)."""
        ...

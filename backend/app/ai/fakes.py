"""Deterministic in-memory fake AI adapters (PRD §15.2, NFR-TEST-02).

Allows the entire backend and test suite to run offline without heavy model
weights or external API keys, and lets tests inject failures or assert call counts.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from uuid import UUID

from app.ai.interfaces import (
    DetectedObject,
    GroundedAnswerOutput,
    NumberedPassage,
    PassageHit,
    TranscriptResult,
)
from app.domain.errors import NoSpeechRecognizedError
from app.domain.models import TextPassage

_WORD_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "at",
        "can",
        "did",
        "do",
        "for",
        "from",
        "have",
        "how",
        "i",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "put",
        "the",
        "to",
        "was",
        "were",
        "what",
        "when",
        "where",
        "who",
        "with",
    }
)


_MIN_IES_LEN = 5
_MIN_PLURAL_LEN = 4


def _stem(word: str) -> str:
    if word.endswith("ies") and len(word) >= _MIN_IES_LEN:
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith("ss") and len(word) >= _MIN_PLURAL_LEN:
        return word[:-1]
    return word


def _tokens(text: str) -> frozenset[str]:
    raw = [_stem(w) for w in _WORD_RE.findall(text.lower()) if w not in _STOPWORDS]
    if raw:
        return frozenset(raw)
    return frozenset(_stem(w) for w in _WORD_RE.findall(text.lower()))


class FakeSpeechRecognizer:
    def __init__(self, default_text: str = "Sample recognized English speech.") -> None:
        self.default_text = default_text
        self.should_fail = False
        self.no_speech = False
        self.calls = 0

    async def transcribe(self, audio_bytes: bytes, *, mime_type: str) -> TranscriptResult:
        self.calls += 1
        if self.should_fail or not audio_bytes:
            raise RuntimeError("speech_failed")
        if self.no_speech or not self.default_text.strip():
            raise NoSpeechRecognizedError()
        _ = mime_type
        return TranscriptResult(text=self.default_text, duration_s=2.5)


class FakeSemanticIndex:
    """In-memory token-overlap similarity index strictly scoped by `owner_id`."""

    def __init__(self) -> None:
        self.should_fail = False
        self._entries: dict[UUID, dict[UUID, list[TextPassage]]] = {}

    async def index_passages(
        self,
        owner_id: UUID,
        memory_id: UUID,
        passages: Sequence[TextPassage],
    ) -> None:
        if self.should_fail:
            raise RuntimeError("index_failed")
        owner_bucket = self._entries.setdefault(owner_id, {})
        owner_bucket[memory_id] = list(passages)

    async def search(
        self,
        owner_id: UUID,
        query: str,
        *,
        top_k: int = 10,
        min_score: float = 0.35,
        allowed_memory_ids: frozenset[UUID] | None = None,
    ) -> list[PassageHit]:
        if self.should_fail:
            raise RuntimeError("search_failed")
        q_tokens = _tokens(query)
        if not q_tokens:
            return []
        hits: list[PassageHit] = []
        for memory_id, passages in self._entries.get(owner_id, {}).items():
            if allowed_memory_ids is not None and memory_id not in allowed_memory_ids:
                continue
            for p in passages:
                p_tokens = _tokens(p.text)
                if not p_tokens:
                    continue
                overlap = len(q_tokens & p_tokens)
                if overlap == 0:
                    continue
                # Normalized overlap score in [0, 1] suitable for deterministic tests.
                score = overlap / min(len(q_tokens), len(p_tokens))
                if score >= min_score:
                    hits.append(
                        PassageHit(passage_id=p.passage_id, memory_id=memory_id, score=score)
                    )
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:top_k]

    async def delete_for_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        self._entries.get(owner_id, {}).pop(memory_id, None)

    async def delete_for_owner(self, owner_id: UUID) -> None:
        self._entries.pop(owner_id, None)

    def count_for_memory(self, owner_id: UUID, memory_id: UUID) -> int:
        return len(self._entries.get(owner_id, {}).get(memory_id, ()))


class FakeObjectDetector:
    def __init__(self, items: Sequence[DetectedObject] | None = None) -> None:
        self.items = list(items) if items is not None else [DetectedObject("keys", 0.91)]
        self.should_fail = False
        self.calls = 0

    async def detect(self, image_bytes: bytes) -> list[DetectedObject]:
        self.calls += 1
        if self.should_fail or not image_bytes:
            raise RuntimeError("detect_failed")
        return list(self.items)


class FakeLanguageModel:
    def __init__(self) -> None:
        self.should_fail = False
        self.calls = 0
        self.last_prompt_question: str | None = None
        self.last_prompt_passages: tuple[NumberedPassage, ...] = ()

    async def answer(
        self,
        question: str,
        passages: Sequence[NumberedPassage],
    ) -> GroundedAnswerOutput:
        self.calls += 1
        self.last_prompt_question = question
        self.last_prompt_passages = tuple(passages)
        if self.should_fail:
            raise RuntimeError("llm_unavailable")
        if not passages:
            return GroundedAnswerOutput(answer="", used_labels=(), insufficient=True)
        first = passages[0]
        return GroundedAnswerOutput(
            answer=f"From your saved record: {first.text}",
            used_labels=(first.label,),
            insufficient=False,
        )

    async def summarize(self, passage: NumberedPassage) -> GroundedAnswerOutput:
        self.calls += 1
        if self.should_fail:
            raise RuntimeError("llm_unavailable")
        return GroundedAnswerOutput(
            answer=f"Summary: {passage.text}",
            used_labels=(passage.label,),
            insufficient=False,
        )

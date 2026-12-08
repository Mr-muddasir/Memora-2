"""SearchService: unified item-location answer OR ranked semantic search (M5, PRD §8.1).

Rules (FR-M5-03..13, FR-BE-15):
- Only Patients may search (`AccessService` / `Role.PATIENT`).
- Searches ONLY the logged-in Patient's own memories (`owner_id = actor.user_id`).
- Item-location questions ("Where are my keys?") return either `item_answer`
  (latest + earlier sightings + fixed statement FR-M5-13) or `item_not_found`
  ("No photo of this item has been saved.") together with normal semantic search
  results for the same text (FR-M5-12).
- Other queries return `results` (best passage per memory, top-K, cosine >= min_relevance,
  with author name/role on consultation records FR-M5-06) or `empty`
  ("No matching memories found." FR-M5-08).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from app.ai.interfaces import PassageHit, SemanticIndex
from app.common.logging import get_logger, hash_user_id
from app.domain.enums import MemoryType, Role
from app.domain.errors import AccessDeniedError, AiUnavailableError, ValidationFailedError
from app.domain.item_question import classify_item_question
from app.domain.models import Actor
from app.domain.passage_splitter import normalize_text
from app.repositories.memory import MemoryRepository
from app.repositories.passage import PassageRepository
from app.repositories.user import ProfileRepository

_log = get_logger(__name__)

NO_RESULTS_MESSAGE = "No matching memories found."
NO_ITEM_STORED_MESSAGE = "No photo of this item has been saved."
NO_PLACE_ENTERED = "No place entered"


class SearchResultKind(StrEnum):
    """Discriminator telling the client which shape of search result was returned."""

    RESULTS = "results"
    EMPTY = "empty"
    ITEM_ANSWER = "item_answer"
    ITEM_NOT_FOUND = "item_not_found"


@dataclass(frozen=True, slots=True)
class ItemSighting:
    """One stored sighting of a detected/user-entered item in a photograph (FR-M5-10/11)."""

    item_id: UUID
    memory_id: UUID
    item_name: str
    item_key: str
    place_label: str
    sighted_at: datetime
    origin: str
    confidence: float | None


class ItemSightingLookup(Protocol):
    """Port implemented by Phase 4's `DetectedItemRepository`."""

    async def list_by_key(self, owner_id: UUID, item_key: str) -> list[ItemSighting]:
        """Return sightings for `(owner_id, item_key)` ordered newest first."""
        ...


class NullItemSightingLookup:
    """Default lookup before Phase 4 vision items are stored."""

    async def list_by_key(self, owner_id: UUID, item_key: str) -> list[ItemSighting]:
        """Return no sightings when item-detection storage is not yet enabled."""
        _ = (owner_id, item_key)
        return []


@dataclass(frozen=True, slots=True)
class RankedMemoryHit:
    """One memory matched by semantic similarity, paired with its best-matching passage."""

    memory_id: UUID
    memory_type: MemoryType
    created_at: datetime
    score: float
    matching_passage: str
    passage_position: int
    author_name: str
    author_role: Role
    place_label: str | None


@dataclass(frozen=True, slots=True)
class SearchOutcome:
    """Full result returned by `SearchService.search()` for any query type."""

    kind: SearchResultKind
    query: str
    message: str | None = None
    items: tuple[RankedMemoryHit, ...] = ()
    item_name: str | None = None
    statement: str | None = None
    latest_sighting: ItemSighting | None = None
    earlier_sightings: tuple[ItemSighting, ...] = ()


def format_item_statement(sighted_at: datetime) -> str:
    """Fixed sentence required by FR-M5-13 / PRD §21."""
    formatted = sighted_at.strftime("%Y-%m-%d %H:%M UTC")
    return f"Last seen in a photo taken on {formatted}. The item may have moved."


class SearchService:
    """Implements `POST /api/v1/search` (PRD §8.1, FR-M5-03..13, FR-BE-15)."""

    def __init__(
        self,
        *,
        semantic_index: SemanticIndex,
        memories: MemoryRepository,
        passages: PassageRepository,
        profiles: ProfileRepository,
        item_lookup: ItemSightingLookup | None = None,
        top_k: int = 10,
        min_relevance: float = 0.35,
    ) -> None:
        self._index = semantic_index
        self._memories = memories
        self._passages = passages
        self._profiles = profiles
        self._items = item_lookup or NullItemSightingLookup()
        self._top_k = top_k
        self._min_relevance = min_relevance

    async def search(self, actor: Actor, *, query_text: str) -> SearchOutcome:
        """Execute a Patient-only search, routing item questions vs semantic queries."""
        # Step 1: Only Patients can search, and always only within their own memories.
        if actor.role is not Role.PATIENT:
            raise AccessDeniedError()

        # Step 2: Normalize whitespace and enforce the 1..1000 character query bound.
        cleaned = normalize_text(query_text)
        if not cleaned or len(cleaned) > 1000:  # noqa: PLR2004
            raise ValidationFailedError("Enter a search query between 1 and 1000 characters.")

        # Step 3: Route "where is X?" queries to structured item sightings first, then fall back
        # to semantic passage search if no photo sighting exists.
        item_match = classify_item_question(cleaned)
        if item_match is not None:
            sightings = await self._items.list_by_key(actor.user_id, item_match.item_key)
            if sightings:
                # Found photo sightings: return the newest one as primary + older ones for history.
                latest = sightings[0]
                _log.info(
                    "search_item_found",
                    user_hash=hash_user_id(actor.user_id),
                    earlier_count=len(sightings) - 1,
                )
                return SearchOutcome(
                    kind=SearchResultKind.ITEM_ANSWER,
                    query=cleaned,
                    item_name=latest.item_name,
                    statement=format_item_statement(latest.sighted_at),
                    latest_sighting=latest,
                    earlier_sightings=tuple(sightings[1:]),
                )

            # No photo sighting found: tell the user and also run semantic search as a fallback.
            ranked = await self._semantic_search(actor.user_id, cleaned)
            _log.info(
                "search_item_not_found",
                user_hash=hash_user_id(actor.user_id),
                fallback_hits=len(ranked),
            )
            return SearchOutcome(
                kind=SearchResultKind.ITEM_NOT_FOUND,
                query=cleaned,
                message=NO_ITEM_STORED_MESSAGE,
                item_name=item_match.raw_item,
                items=tuple(ranked),
            )

        # Step 4: General query -> run semantic vector search across the Patient's passages.
        ranked = await self._semantic_search(actor.user_id, cleaned)
        _log.info("search_semantic", user_hash=hash_user_id(actor.user_id), hits=len(ranked))
        if not ranked:
            return SearchOutcome(
                kind=SearchResultKind.EMPTY,
                query=cleaned,
                message=NO_RESULTS_MESSAGE,
            )
        return SearchOutcome(
            kind=SearchResultKind.RESULTS,
            query=cleaned,
            items=tuple(ranked),
        )

    async def _semantic_search(self, owner_id: UUID, query: str) -> list[RankedMemoryHit]:
        """Run vector search, keep the best passage per memory, and hydrate metadata."""
        # Fetch extra passage hits (3x top_k) so deduplicating to one best passage per memory
        # still leaves enough distinct memories for top_k.
        try:
            raw_hits = await self._index.search(
                owner_id,
                query,
                top_k=self._top_k * 3,
                min_score=self._min_relevance,
            )
        except AiUnavailableError:
            raise
        except Exception as exc:
            raise AiUnavailableError() from exc

        # Keep only the highest-scoring passage for each memory above the relevance threshold.
        best_by_memory: dict[UUID, PassageHit] = {}
        for hit in raw_hits:
            if hit.score < self._min_relevance:
                continue
            existing = best_by_memory.get(hit.memory_id)
            if existing is None or hit.score > existing.score:
                best_by_memory[hit.memory_id] = hit

        # Sort distinct memories by score descending and cap at top_k.
        ordered_best = sorted(best_by_memory.values(), key=lambda h: h.score, reverse=True)[
            : self._top_k
        ]
        if not ordered_best:
            return []

        # Batch-fetch the memory documents, passage texts, and author display names.
        memories_by_id = await self._memories.get_many(
            owner_id, [h.memory_id for h in ordered_best]
        )
        passages_by_id = await self._passages.get_many(
            owner_id, [h.passage_id for h in ordered_best]
        )
        author_names = await self._profiles.get_names_by_ids(
            {m.author_id for m in memories_by_id.values()}
        )

        # Assemble the final ranked hit objects, falling back to "Former user" if deleted.
        results: list[RankedMemoryHit] = []
        for hit in ordered_best:
            mem = memories_by_id.get(hit.memory_id)
            if mem is None:
                continue
            passage = passages_by_id.get(hit.passage_id)
            results.append(
                RankedMemoryHit(
                    memory_id=mem.memory_id,
                    memory_type=mem.memory_type,
                    created_at=mem.created_at,
                    score=round(hit.score, 4),
                    matching_passage=(passage.text if passage is not None else mem.search_text),
                    passage_position=passage.position if passage is not None else 0,
                    author_name=author_names.get(mem.author_id, "Former user"),
                    author_role=mem.author_role,
                    place_label=mem.place_label,
                )
            )
        return results

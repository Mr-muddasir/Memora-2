"""Search and spoken-query recognition routes (PRD §8, §8.1, FR-M4-02/06, FR-M5-03..13)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.common.deps import get_current_actor, rate_limit
from app.domain.enums import MemoryType, Role
from app.domain.models import Actor
from app.services.search import (
    ItemSighting,
    RankedMemoryHit,
    SearchOutcome,
    SearchResultKind,
    SearchService,
)
from app.services.speech import SpeechService

router = APIRouter(prefix="/search", tags=["search"])

_SearchRateLimit = Depends(rate_limit("search"))


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=1000)


class VoiceRecognitionResponse(BaseModel):
    recognized_text: str


class RankedHitResponse(BaseModel):
    memory_id: UUID
    type: MemoryType
    created_at: datetime
    score: float
    matching_passage: str
    passage_position: int
    author_name: str
    author_role: Role
    place_label: str | None

    @classmethod
    def from_domain(cls, hit: RankedMemoryHit) -> RankedHitResponse:
        return cls(
            memory_id=hit.memory_id,
            type=hit.memory_type,
            created_at=hit.created_at,
            score=hit.score,
            matching_passage=hit.matching_passage,
            passage_position=hit.passage_position,
            author_name=hit.author_name,
            author_role=hit.author_role,
            place_label=hit.place_label,
        )


class ItemSightingResponse(BaseModel):
    item_id: UUID
    memory_id: UUID
    item_name: str
    item_key: str
    place_label: str
    sighted_at: datetime
    origin: str
    confidence: float | None

    @classmethod
    def from_domain(cls, s: ItemSighting) -> ItemSightingResponse:
        return cls(
            item_id=s.item_id,
            memory_id=s.memory_id,
            item_name=s.item_name,
            item_key=s.item_key,
            place_label=s.place_label,
            sighted_at=s.sighted_at,
            origin=s.origin,
            confidence=s.confidence,
        )


class SearchResponse(BaseModel):
    """Unified search response covering ranked passages, item sightings, or empty results."""

    kind: SearchResultKind
    query: str
    message: str | None = None
    items: list[RankedHitResponse] = Field(default_factory=list)
    item_name: str | None = None
    statement: str | None = None
    latest: ItemSightingResponse | None = None
    earlier: list[ItemSightingResponse] = Field(default_factory=list)

    @classmethod
    def from_domain(cls, outcome: SearchOutcome) -> SearchResponse:
        return cls(
            kind=outcome.kind,
            query=outcome.query,
            message=outcome.message,
            items=[RankedHitResponse.from_domain(h) for h in outcome.items],
            item_name=outcome.item_name,
            statement=outcome.statement,
            latest=(
                ItemSightingResponse.from_domain(outcome.latest_sighting)
                if outcome.latest_sighting
                else None
            ),
            earlier=[ItemSightingResponse.from_domain(s) for s in outcome.earlier_sightings],
        )


def _search_service(request: Request) -> SearchService:
    svc: SearchService = request.app.state.search_service
    return svc


def _speech_service(request: Request) -> SpeechService:
    svc: SpeechService = request.app.state.speech_service
    return svc


@router.post("", dependencies=[_SearchRateLimit])
async def search_memories(
    body: SearchRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[SearchService, Depends(_search_service)],
) -> SearchResponse:
    """Search a Patient's memories by natural-language query or item-location question."""
    outcome = await service.search(actor, query_text=body.text)
    return SearchResponse.from_domain(outcome)


@router.post("/voice", dependencies=[_SearchRateLimit])
async def recognize_voice_query(
    file: Annotated[UploadFile, File()],
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[SpeechService, Depends(_speech_service)],
    duration_s: Annotated[float | None, Form()] = None,
) -> VoiceRecognitionResponse:
    """Synchronously transcribe a spoken query/place label for user confirmation (FR-M4-06)."""
    raw_bytes = await file.read()
    recognized = await service.recognize_short_speech(
        actor,
        audio_bytes=raw_bytes,
        declared_duration_s=duration_s,
    )
    return VoiceRecognitionResponse(recognized_text=recognized)

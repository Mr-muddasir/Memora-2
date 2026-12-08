"""Memory capture, listing, detail, edit, retry and deletion routes (PRD §8, M3 & M10).

Handles creating memories (text notes, voice recordings, transcripts, and
doctor care notes), listing and filtering memories for a Patient, reading
single memories or private voice audio, editing, deleting, and retrying failed
background processing.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.datastructures import UploadFile as StarletteUploadFile

from app.common.deps import get_current_actor, rate_limit
from app.common.pagination import Page
from app.domain.enums import MemoryStatus, MemoryType, Role
from app.domain.errors import UnsupportedMediaError, ValidationFailedError
from app.domain.models import Actor, Memory
from app.services.memory import MemoryService

router = APIRouter(tags=["memories"])

_PREVIEW_CHARS = 180


class CreateTextNoteRequest(BaseModel):
    """Payload for a Patient creating a plain text memory."""

    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1)


class CreateTranscriptJsonRequest(BaseModel):
    """JSON payload for saving a transcript (Patient self-capture or Caretaker for a Patient)."""

    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1)
    patient_id: UUID | None = None


class CreateCareNoteRequest(BaseModel):
    """Payload for an actively linked Doctor writing a care note for a Patient."""

    model_config = ConfigDict(extra="forbid")
    patient_id: UUID
    text: str = Field(min_length=1)


class UpdateMemoryRequest(BaseModel):
    """Partial update payload for editing a memory's text or voice transcript."""

    model_config = ConfigDict(extra="forbid")
    text: str | None = None
    transcript: str | None = None


class MemoryResponse(BaseModel):
    """API representation of a memory; list views omit full `text`/`transcript`."""

    memory_id: UUID
    owner_id: UUID
    author_id: UUID
    author_name: str
    author_role: Role
    type: MemoryType
    status: MemoryStatus
    error_code: str | None
    preview: str
    text: str | None
    transcript: str | None
    has_audio: bool
    duration_s: float | None
    place_label: str | None
    sighted_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, m: Memory, *, include_full: bool = True) -> MemoryResponse:
        """Map a `Memory` domain object to the API schema, trimming preview text."""
        # Build a short 180-char snippet from whichever text field is populated.
        source_text = m.text or m.transcript or m.place_label or ""
        preview = (
            source_text[:_PREVIEW_CHARS].rstrip() + "…"
            if len(source_text) > _PREVIEW_CHARS
            else source_text
        )
        return cls(
            memory_id=m.memory_id,
            owner_id=m.owner_id,
            author_id=m.author_id,
            author_name=m.author_name,
            author_role=m.author_role,
            type=m.memory_type,
            status=m.status,
            error_code=m.error_code,
            preview=preview,
            text=m.text if include_full else None,
            transcript=m.transcript if include_full else None,
            has_audio=bool(m.audio_ref),
            duration_s=m.duration_s,
            place_label=m.place_label,
            sighted_at=m.sighted_at,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )


def _memory_service(request: Request) -> MemoryService:
    """Pull the shared `MemoryService` instance from `app.state`."""
    svc: MemoryService = request.app.state.memory_service
    return svc


@router.post(
    "/memories/text",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("default"))],
)
async def create_text_note(
    body: CreateTextNoteRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> MemoryResponse:
    """Save a Patient's text note and enqueue passage indexing."""
    # Service checks Patient role, stores the memory, and queues embedding generation.
    memory = await service.create_text_note(actor, text=body.text)
    return MemoryResponse.from_domain(memory)


@router.post(
    "/memories/voice",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("default"))],
)
async def create_voice_note(
    file: Annotated[UploadFile, File()],
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
    duration_s: Annotated[float | None, Form()] = None,
) -> MemoryResponse:
    """Store a Patient's voice recording and enqueue Whisper transcription + indexing."""
    # Read uploaded audio bytes from the multipart form field.
    raw_bytes = await file.read()
    # Service validates audio size/format/duration, saves to GridFS, and queues transcription.
    memory = await service.create_voice_note(
        actor,
        audio_bytes=raw_bytes,
        declared_duration_s=duration_s,
    )
    return MemoryResponse.from_domain(memory)


@router.post(
    "/memories/transcript",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("default"))],
)
async def create_transcript(
    request: Request,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> MemoryResponse:
    """Accepts JSON (`{text, patient_id?}`) or multipart `.txt` (`file`, `patient_id?`)."""
    content_type = request.headers.get("content-type", "")
    # Branch 1: JSON body containing raw transcript text (and optional patient_id).
    if content_type.startswith("application/json"):
        try:
            raw_json = await request.json()
            parsed = CreateTranscriptJsonRequest.model_validate(raw_json)
        except (ValueError, ValidationError) as exc:
            raise ValidationFailedError("Invalid transcript request body.") from exc
        memory = await service.create_transcript(
            actor, patient_id=parsed.patient_id, text=parsed.text
        )
        return MemoryResponse.from_domain(memory)

    # Branch 2: Multipart form upload containing a `.txt` file (and optional patient_id).
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        raw_pid = form.get("patient_id")
        patient_id: UUID | None = None
        if isinstance(raw_pid, str) and raw_pid.strip():
            try:
                patient_id = UUID(raw_pid.strip())
            except ValueError as exc:
                raise ValidationFailedError("Invalid patient_id.") from exc

        upload = form.get("file")
        if not isinstance(upload, StarletteUploadFile):
            raise ValidationFailedError("A .txt file is required.")
        raw_bytes = await upload.read()
        # Service validates UTF-8 text and `.txt` metadata, then saves & queues indexing.
        memory = await service.create_transcript_from_txt(
            actor,
            patient_id=patient_id,
            filename=upload.filename,
            content_type=upload.content_type,
            raw_bytes=raw_bytes,
        )
        return MemoryResponse.from_domain(memory)

    # Reject any other Content-Type with HTTP 415 Unsupported Media Type.
    raise UnsupportedMediaError("Use application/json or multipart/form-data.")


@router.post(
    "/memories/care-note",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("default"))],
)
async def create_care_note(
    body: CreateCareNoteRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> MemoryResponse:
    """Allow an actively linked Doctor to create a care note for a Patient."""
    # Service verifies Doctor role and active CareLink before persisting and indexing.
    memory = await service.create_care_note(actor, patient_id=body.patient_id, text=body.text)
    return MemoryResponse.from_domain(memory)


@router.get("/patients/{patient_id}/memories")
async def list_patient_memories(
    patient_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
    *,
    memory_type: Annotated[MemoryType | None, Query(alias="type")] = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    item: Annotated[str | None, Query(max_length=100)] = None,
    cursor: str | None = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
) -> Page[MemoryResponse]:
    """List role-filtered memories for `patient_id` with cursor pagination."""
    # Service enforces access policy (e.g., Caretakers only see transcripts) and filters.
    page = await service.list_patient_memories(
        actor,
        patient_id=patient_id,
        memory_type=memory_type,
        date_from=date_from,
        date_to=date_to,
        item_name=item,
        cursor_token=cursor,
        limit=limit,
    )
    # Omit full `text`/`transcript` in list responses to keep payloads small; send `preview`.
    return Page(
        items=[MemoryResponse.from_domain(m, include_full=False) for m in page.items],
        next_cursor=page.next_cursor,
    )


@router.get("/memories/{memory_id}")
async def get_memory(
    memory_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> MemoryResponse:
    """Return full details of a single memory after access-policy verification."""
    # Fetch memory and verify the caller is allowed to read this specific memory type.
    memory = await service.get_memory(actor, memory_id)
    return MemoryResponse.from_domain(memory, include_full=True)


@router.get("/memories/{memory_id}/audio")
async def get_memory_audio(
    memory_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> Response:
    """Stream the private audio recording for a voice note."""
    # Verify read access, load raw audio bytes from GridFS, and return with MIME type.
    audio_bytes, media_type = await service.get_voice_audio(actor, memory_id)
    return Response(content=audio_bytes, media_type=media_type)


@router.patch("/memories/{memory_id}")
async def update_memory(
    memory_id: UUID,
    body: UpdateMemoryRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> MemoryResponse:
    """Edit a memory's text or voice transcript and trigger re-indexing."""
    # Service checks edit permissions, updates MongoDB, and re-runs passage embedding.
    memory = await service.update_memory(
        actor, memory_id, text=body.text, transcript=body.transcript
    )
    return MemoryResponse.from_domain(memory, include_full=True)


@router.delete("/memories/{memory_id}", status_code=status.HTTP_202_ACCEPTED)
async def delete_memory(
    memory_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> dict[str, str]:
    """Schedule idempotent deletion of a memory and its passages, embeddings, and files."""
    # Verify delete permission, mark memory deleting, and purge Postgres/GridFS artifacts.
    await service.delete_memory(actor, memory_id)
    return {"status": "deleting"}


@router.post("/memories/{memory_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_memory(
    memory_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[MemoryService, Depends(_memory_service)],
) -> MemoryResponse:
    """Re-enqueue background processing for a memory in `failed` status."""
    # Reset status to `processing` and re-queue transcription/indexing.
    memory = await service.retry_memory(actor, memory_id)
    return MemoryResponse.from_domain(memory, include_full=True)

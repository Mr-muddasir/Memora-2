"""MemoryService: capture, pipeline, retrieval, edit, retry, deletion (M3, M4, M5, M10)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4

from app.ai.interfaces import SemanticIndex, SpeechRecognizer
from app.common.clock import Clock
from app.common.logging import get_logger, hash_user_id
from app.common.pagination import Cursor, Page
from app.domain.audio_validation import validate_audio_bytes
from app.domain.enums import Action, MemoryStatus, MemoryType, Role
from app.domain.errors import (
    AccessDeniedError,
    NoSpeechRecognizedError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaError,
    ValidationFailedError,
)
from app.domain.memory_state import require_retryable
from app.domain.models import Actor, Memory, TextPassage
from app.domain.passage_splitter import normalize_text, split_into_passages
from app.repositories.files import FileStorage, build_storage_key
from app.repositories.memory import MemoryListQuery, MemoryRepository
from app.repositories.passage import PassageRepository
from app.repositories.user import ProfileRepository
from app.services.access import AccessService

_log = get_logger(__name__)
_MAX_PIPELINE_ATTEMPTS = 3


class MemoryJobScheduler(Protocol):
    """Port for scheduling background memory processing and repeatable deletion."""

    async def schedule_process(self, owner_id: UUID, memory_id: UUID) -> None: ...

    async def schedule_delete(self, owner_id: UUID, memory_id: UUID) -> None: ...


class MemoryService:
    """Implements Phase 2 memory capture, processing pipeline, filters, edit/delete/retry."""

    def __init__(
        self,
        *,
        memories: MemoryRepository,
        passages: PassageRepository,
        semantic_index: SemanticIndex,
        files: FileStorage,
        profiles: ProfileRepository,
        access: AccessService,
        scheduler: MemoryJobScheduler,
        clock: Clock,
        speech_recognizer: SpeechRecognizer | None = None,
        audio_bucket: str = "memora-audio",
        max_voice_seconds: int = 300,
        max_transcript_chars: int = 100_000,
        max_transcript_file_bytes: int = 1024 * 1024,
        default_page_size: int = 20,
        passage_words: int = 160,
        passage_overlap: int = 20,
    ) -> None:
        self._memories = memories
        self._passages = passages
        self._index = semantic_index
        self._speech = speech_recognizer
        self._files = files
        self._profiles = profiles
        self._access = access
        self._scheduler = scheduler
        self._clock = clock
        self._audio_bucket = audio_bucket
        self._max_voice_seconds = max_voice_seconds
        self._max_transcript_chars = max_transcript_chars
        self._max_transcript_file_bytes = max_transcript_file_bytes
        self._default_page_size = default_page_size
        self._passage_words = passage_words
        self._passage_overlap = passage_overlap

    async def create_text_note(self, actor: Actor, *, text: str) -> Memory:
        """Patient creates a personal text note (FR-M3-01, FR-M3-02)."""
        await self._access.require(
            actor, actor.user_id, MemoryType.TEXT_NOTE.data_type, Action.CREATE
        )
        clean = self._require_non_empty_text(text, max_chars=self._max_transcript_chars)
        return await self._save_and_enqueue(
            owner_id=actor.user_id,
            actor=actor,
            memory_type=MemoryType.TEXT_NOTE,
            text=clean,
        )

    async def create_voice_note(
        self,
        actor: Actor,
        *,
        audio_bytes: bytes,
        declared_duration_s: float | None = None,
    ) -> Memory:
        """Patient saves a voice note: keep audio first, transcribe in job (FR-M3-03..06)."""
        await self._access.require(
            actor, actor.user_id, MemoryType.VOICE_NOTE.data_type, Action.CREATE
        )
        validated = validate_audio_bytes(
            audio_bytes,
            max_seconds=self._max_voice_seconds,
            declared_duration_s=declared_duration_s,
        )
        memory_id = uuid4()
        key = build_storage_key(self._audio_bucket, actor.user_id, memory_id, validated.extension)
        # Persist the audio file before enqueueing transcription so failed jobs can be retried.
        await self._files.put(key, audio_bytes, content_type=validated.mime_type)

        now = self._clock.now()
        memory = Memory(
            memory_id=memory_id,
            owner_id=actor.user_id,
            author_id=actor.user_id,
            author_role=actor.role,
            memory_type=MemoryType.VOICE_NOTE,
            status=MemoryStatus.PROCESSING,
            created_at=now,
            updated_at=now,
            audio_ref=key,
            duration_s=declared_duration_s,
        )
        await self._memories.create(memory)
        _log.info(
            "voice_memory_created",
            memory_id=str(memory_id),
            owner_hash=hash_user_id(actor.user_id),
        )
        await self._scheduler.schedule_process(actor.user_id, memory_id)
        return (await self._hydrate_authors([memory]))[0]

    async def get_voice_audio(self, actor: Actor, memory_id: UUID) -> tuple[bytes, str]:
        """Stream original audio of a saved voice note to its Patient owner (FR-M3-06)."""
        memory = await self._load_authorized(actor, memory_id, Action.VIEW)
        if memory.memory_type is not MemoryType.VOICE_NOTE or not memory.audio_ref:
            raise NotFoundError()
        audio_bytes = await self._files.get(memory.audio_ref)
        validated = validate_audio_bytes(audio_bytes, max_seconds=self._max_voice_seconds)
        return audio_bytes, validated.mime_type

    async def create_transcript(
        self, actor: Actor, *, patient_id: UUID | None, text: str
    ) -> Memory:
        """Patient or linked Doctor saves a pasted consultation transcript (FR-M3-10..13)."""
        target_patient = self._resolve_target_patient(actor, patient_id)
        await self._access.require(
            actor, target_patient, MemoryType.CONSULTATION_TRANSCRIPT.data_type, Action.CREATE
        )
        clean = self._require_non_empty_text(text, max_chars=self._max_transcript_chars)
        return await self._save_and_enqueue(
            owner_id=target_patient,
            actor=actor,
            memory_type=MemoryType.CONSULTATION_TRANSCRIPT,
            text=clean,
        )

    async def create_transcript_from_txt(
        self,
        actor: Actor,
        *,
        patient_id: UUID | None,
        filename: str | None,
        content_type: str | None,
        raw_bytes: bytes,
    ) -> Memory:
        """Patient or linked Doctor uploads a UTF-8 `.txt` transcript (FR-M3-11, FR-M3-12)."""
        target_patient = self._resolve_target_patient(actor, patient_id)
        await self._access.require(
            actor, target_patient, MemoryType.CONSULTATION_TRANSCRIPT.data_type, Action.CREATE
        )
        text = self._validate_and_decode_txt(filename, content_type, raw_bytes)
        return await self._save_and_enqueue(
            owner_id=target_patient,
            actor=actor,
            memory_type=MemoryType.CONSULTATION_TRANSCRIPT,
            text=text,
        )

    async def create_care_note(self, actor: Actor, *, patient_id: UUID, text: str) -> Memory:
        """Linked Doctor writes a care note for a patient (FR-M3-14)."""
        await self._access.require(actor, patient_id, MemoryType.CARE_NOTE.data_type, Action.CREATE)
        clean = self._require_non_empty_text(text, max_chars=self._max_transcript_chars)
        return await self._save_and_enqueue(
            owner_id=patient_id,
            actor=actor,
            memory_type=MemoryType.CARE_NOTE,
            text=clean,
        )

    async def _save_and_enqueue(
        self,
        *,
        owner_id: UUID,
        actor: Actor,
        memory_type: MemoryType,
        text: str,
    ) -> Memory:
        """Save original content first with status Processing, then enqueue job (NFR-REL-01)."""
        now = self._clock.now()
        memory = Memory(
            memory_id=uuid4(),
            owner_id=owner_id,
            author_id=actor.user_id,
            author_role=actor.role,
            memory_type=memory_type,
            status=MemoryStatus.PROCESSING,
            created_at=now,
            updated_at=now,
            text=text,
            search_text=text,
        )
        await self._memories.create(memory)
        _log.info(
            "memory_created",
            memory_id=str(memory.memory_id),
            memory_type=memory_type.value,
            owner_hash=hash_user_id(owner_id),
            author_hash=hash_user_id(actor.user_id),
        )
        await self._scheduler.schedule_process(owner_id, memory.memory_id)
        return (await self._hydrate_authors([memory]))[0]

    async def process_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        """Idempotent pipeline: (transcribe voice) -> split passages -> index -> Ready | Failed."""
        # Step 1: Load the memory; if it was already deleted, exit quietly.
        memory = await self._memories.get(owner_id, memory_id)
        if memory is None:
            return

        # Step 2: For voice notes without a transcript yet, run Whisper speech-to-text first.
        new_transcript: str | None = None
        if memory.memory_type is MemoryType.VOICE_NOTE and not memory.transcript:
            ok, transcript_or_err = await self._transcribe_voice_memory(memory)
            if not ok:
                # Mark the memory Failed with an error code so the user can retry later.
                await self._memories.update_processing_result(
                    owner_id,
                    memory_id,
                    status=MemoryStatus.FAILED,
                    search_text="",
                    updated_at=self._clock.now(),
                    error_code=transcript_or_err,
                )
                return
            new_transcript = transcript_or_err
            memory = replace(memory, transcript=new_transcript, search_text=new_transcript)

        # Step 3: Split the searchable text into overlapping word-window passages for embeddings.
        searchable = self._build_search_text(memory)
        passage_strings = split_into_passages(
            searchable,
            target_words=self._passage_words,
            overlap_words=self._passage_overlap,
        )
        passages = [
            TextPassage(
                passage_id=pid,
                owner_id=owner_id,
                memory_id=memory_id,
                position=idx,
                text=chunk,
                representation_ref=pid,
            )
            for idx, chunk in enumerate(passage_strings)
            for pid in (uuid4(),)
        ]

        # Step 4: Replace passages in MongoDB and upsert MiniLM vectors in pgvector (with retries).
        last_err: Exception | None = None
        for _attempt in range(1, _MAX_PIPELINE_ATTEMPTS + 1):
            try:
                await self._passages.replace_for_memory(owner_id, memory_id, passages)
                await self._index.index_passages(owner_id, memory_id, passages)
                last_err = None
                break
            except Exception as exc:  # noqa: BLE001
                last_err = exc

        # Step 5: Transition the memory to READY on success, or FAILED if retries ran out.
        now = self._clock.now()
        if last_err is None:
            await self._memories.update_processing_result(
                owner_id,
                memory_id,
                status=MemoryStatus.READY,
                search_text=searchable,
                updated_at=now,
                error_code=None,
                transcript=new_transcript,
            )
            _log.info("memory_processed", memory_id=str(memory_id), passages=len(passages))
        else:
            await self._memories.update_processing_result(
                owner_id,
                memory_id,
                status=MemoryStatus.FAILED,
                search_text=searchable,
                updated_at=now,
                error_code="PROCESSING_FAILED",
                transcript=new_transcript,
            )
            _log.warning(
                "memory_processing_failed",
                memory_id=str(memory_id),
                error_type=type(last_err).__name__,
            )

    async def _transcribe_voice_memory(self, memory: Memory) -> tuple[bool, str]:
        """Transcribe saved audio with retries; returns `(True, text)` or `(False, error_code)`."""
        if not memory.audio_ref or self._speech is None:
            return False, "SPEECH_UNAVAILABLE"
        audio_bytes = await self._files.get(memory.audio_ref)
        validated = validate_audio_bytes(audio_bytes, max_seconds=self._max_voice_seconds)
        for _attempt in range(1, _MAX_PIPELINE_ATTEMPTS + 1):
            try:
                res = await self._speech.transcribe(audio_bytes, mime_type=validated.mime_type)
                clean = normalize_text(res.text)
                if not clean:
                    return False, "NO_SPEECH"
            except NoSpeechRecognizedError:
                return False, "NO_SPEECH"
            except Exception as exc:  # noqa: BLE001
                _log.warning(
                    "voice_transcription_attempt_failed",
                    memory_id=str(memory.memory_id),
                    error_type=type(exc).__name__,
                )
            else:
                return True, clean
        return False, "TRANSCRIPTION_FAILED"

    async def list_patient_memories(
        self,
        actor: Actor,
        *,
        patient_id: UUID,
        memory_type: MemoryType | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        item_name: str | None = None,
        cursor_token: str | None = None,
        limit: int | None = None,
    ) -> Page[Memory]:
        """List memories permitted by Table 2.2 with AND filters (FR-M10-01..06, 12, 18)."""
        # Determine which memory types this caller is allowed to see for `patient_id`.
        allowed = await self._allowed_view_types(actor, patient_id)
        if not allowed:
            raise AccessDeniedError()
        if memory_type is not None and memory_type not in allowed:
            raise AccessDeniedError()
        if date_from is not None and date_to is not None and date_from > date_to:
            raise ValidationFailedError("Start date cannot be after end date.")

        # Clamp page size to 1..100 and decode the opaque cursor if provided.
        page_size = min(max(limit or self._default_page_size, 1), 100)
        cursor = Cursor.decode(cursor_token) if cursor_token else None
        # Doctors/Caretakers who can only view their *own* transcripts get an author filter here.
        consultation_author = self._access.author_filter(
            actor, MemoryType.CONSULTATION_TRANSCRIPT.data_type, Action.VIEW
        )
        query = MemoryListQuery(
            allowed_types=allowed,
            memory_type=memory_type,
            date_from=date_from,
            date_to=date_to,
            item_name=item_name,
            consultation_author_id=consultation_author,
            cursor=cursor,
            limit=page_size,
        )
        items, next_cursor = await self._memories.list_for_owner(patient_id, query)
        hydrated = await self._hydrate_authors(items)
        return Page(
            items=hydrated,
            next_cursor=next_cursor.encode() if next_cursor else None,
        )

    async def get_memory(self, actor: Actor, memory_id: UUID) -> Memory:
        """Load a single memory after checking role, active link and authorship (FR-M10-08)."""
        memory = await self._load_authorized(actor, memory_id, Action.VIEW)
        return (await self._hydrate_authors([memory]))[0]

    async def update_memory(
        self,
        actor: Actor,
        memory_id: UUID,
        *,
        text: str | None = None,
        transcript: str | None = None,
    ) -> Memory:
        """Edit text note, voice transcript, or Doctor's care note (FR-M3-19, 20, FR-M5-01)."""
        # Verify EDIT permission (Patient owns notes/voice; Doctor owns their own care notes).
        memory = await self._load_authorized(actor, memory_id, Action.EDIT)
        now = self._clock.now()

        # Update the appropriate field (`text` vs `transcript`) and reset status to PROCESSING.
        if memory.memory_type in {MemoryType.TEXT_NOTE, MemoryType.CARE_NOTE}:
            if text is None:
                raise ValidationFailedError("Text is required.")
            clean = self._require_non_empty_text(text, max_chars=self._max_transcript_chars)
            await self._memories.update_text(
                memory.owner_id,
                memory_id,
                text=clean,
                transcript=None,
                search_text=clean,
                status=MemoryStatus.PROCESSING,
                updated_at=now,
            )
        elif memory.memory_type is MemoryType.VOICE_NOTE:
            if transcript is None:
                raise ValidationFailedError("Transcript text is required.")
            clean = self._require_non_empty_text(transcript, max_chars=self._max_transcript_chars)
            await self._memories.update_text(
                memory.owner_id,
                memory_id,
                text=None,
                transcript=clean,
                search_text=clean,
                status=MemoryStatus.PROCESSING,
                updated_at=now,
            )
        else:
            raise ValidationFailedError("This memory type cannot be edited as text.")

        # Re-enqueue background passage splitting and embedding generation for the edited text.
        await self._scheduler.schedule_process(memory.owner_id, memory_id)
        updated = await self._memories.get(memory.owner_id, memory_id)
        assert updated is not None  # noqa: S101
        return (await self._hydrate_authors([updated]))[0]

    async def retry_memory(self, actor: Actor, memory_id: UUID) -> Memory:
        """Retry a Failed memory without re-entering content (FR-M3-18)."""
        # Only the Patient owner or original author may retry, and only from `failed` state.
        memory = await self._load_authorized(actor, memory_id, Action.VIEW)
        if actor.user_id not in {memory.owner_id, memory.author_id}:
            raise NotFoundError()
        next_status = require_retryable(memory.status)
        await self._memories.set_status(
            memory.owner_id,
            memory_id,
            status=next_status,
            updated_at=self._clock.now(),
            error_code=None,
        )
        # Re-enqueue background passage splitting and embedding generation for the edited text.
        await self._scheduler.schedule_process(memory.owner_id, memory_id)
        updated = await self._memories.get(memory.owner_id, memory_id)
        assert updated is not None  # noqa: S101
        return (await self._hydrate_authors([updated]))[0]

    async def delete_memory(self, actor: Actor, memory_id: UUID) -> None:
        """Authorize deletion and schedule repeatable cleanup (FR-M3-21, FR-M5-02)."""
        memory = await self._load_authorized(actor, memory_id, Action.DELETE)
        await self._scheduler.schedule_delete(memory.owner_id, memory_id)

    async def execute_delete_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        """Idempotent deletion of memory document, passages, embeddings and files (NFR-REL-04)."""
        # Delete derived index & files first, then remove the MongoDB memory document last.
        memory = await self._memories.get(owner_id, memory_id)
        await self._index.delete_for_memory(owner_id, memory_id)
        await self._passages.delete_for_memory(owner_id, memory_id)
        if memory is not None:
            for ref in (memory.audio_ref, memory.photo_ref, memory.thumbnail_ref):
                if ref:
                    await self._files.delete(ref)
        await self._memories.delete(owner_id, memory_id)
        _log.info("memory_deleted", memory_id=str(memory_id), owner_hash=hash_user_id(owner_id))

    async def cleanup_owner_data(self, user_id: UUID, role: Role) -> None:
        """Account deletion hook (FR-BE-11, FR-M1-19).

        Removes memories owned by `user_id` (a Patient). Doctor-authored transcripts
        and care notes have `owner_id = patient_id`, so deleting a Doctor account
        leaves patient records intact (FR-M1-19).
        """
        _ = role
        await self._index.delete_for_owner(user_id)
        await self._passages.delete_all_for_owner(user_id)
        await self._files.delete_for_owner(user_id)
        await self._memories.delete_all_for_owner(user_id)

    async def _load_authorized(self, actor: Actor, memory_id: UUID, action: Action) -> Memory:
        """Look up a memory by ID and verify `actor` has permission for `action`."""
        # Find the owner first so the main lookup stays scoped by `owner_id`.
        owner_id = await self._memories.find_by_id_unscoped_owner(memory_id)
        if owner_id is None:
            raise NotFoundError()
        memory = await self._memories.get(owner_id, memory_id)
        if memory is None:
            raise NotFoundError()
        # `require_record` raises 404 (not 403) if denied, preventing ID probing.
        await self._access.require_record(
            actor,
            owner_id,
            memory.memory_type.data_type,
            action,
            author_id=memory.author_id,
        )
        return memory

    async def _allowed_view_types(self, actor: Actor, patient_id: UUID) -> frozenset[MemoryType]:
        """Compute the set of MemoryTypes `actor` is allowed to list for `patient_id`."""
        allowed: set[MemoryType] = set()
        for mtype in MemoryType:
            try:
                await self._access.require(actor, patient_id, mtype.data_type, Action.VIEW)
                allowed.add(mtype)
            except AccessDeniedError:
                continue
        return frozenset(allowed)

    async def _hydrate_authors(self, memories: list[Memory]) -> list[Memory]:
        """Attach current author display names from Postgres (or 'Former user' if deleted)."""
        author_ids = {m.author_id for m in memories}
        names = await self._profiles.get_names_by_ids(author_ids)
        return [replace(m, author_name=names.get(m.author_id, "Former user")) for m in memories]

    @staticmethod
    def _resolve_target_patient(actor: Actor, patient_id: UUID | None) -> UUID:
        """Determine which Patient owns a transcript (self for Patient, explicit for member)."""
        if actor.role is Role.PATIENT:
            if patient_id is not None and patient_id != actor.user_id:
                raise AccessDeniedError()
            return actor.user_id
        if patient_id is None:
            raise ValidationFailedError("A linked patient must be chosen.")
        return patient_id

    @staticmethod
    def _require_non_empty_text(raw: str, *, max_chars: int) -> str:
        cleaned = normalize_text(raw)
        if not cleaned:
            raise ValidationFailedError("Text cannot be empty or contain only spaces.")
        if len(cleaned) > max_chars:
            raise PayloadTooLargeError(
                f"Text exceeds the maximum length of {max_chars} characters."
            )
        return cleaned

    def _validate_and_decode_txt(
        self,
        filename: str | None,
        content_type: str | None,
        raw_bytes: bytes,
    ) -> str:
        """Validate `.txt` extension, size <= 1 MB, UTF-8 text (no binary NUL bytes), non-empty."""
        if not filename or not filename.lower().endswith(".txt"):
            raise UnsupportedMediaError("Only .txt transcript files are supported.")
        if content_type and not (
            content_type.startswith("text/plain") or content_type == "application/octet-stream"
        ):
            raise UnsupportedMediaError("Only plain-text (.txt) files are supported.")
        if len(raw_bytes) > self._max_transcript_file_bytes:
            raise PayloadTooLargeError("Transcript file exceeds the 1 MB limit.")
        if b"\x00" in raw_bytes:
            raise UnsupportedMediaError("Binary files are not supported; upload a UTF-8 .txt file.")
        try:
            decoded = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise UnsupportedMediaError("Transcript file must be valid UTF-8 text.") from exc
        return self._require_non_empty_text(decoded, max_chars=self._max_transcript_chars)

    @staticmethod
    def _build_search_text(memory: Memory) -> str:
        if memory.memory_type in {
            MemoryType.TEXT_NOTE,
            MemoryType.CONSULTATION_TRANSCRIPT,
            MemoryType.CARE_NOTE,
        }:
            return memory.text or ""
        if memory.memory_type is MemoryType.VOICE_NOTE:
            return memory.transcript or ""
        return memory.search_text

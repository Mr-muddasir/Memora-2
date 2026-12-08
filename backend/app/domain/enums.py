"""Core enums shared by every layer. Values match the database and API strings."""

from enum import StrEnum


class Role(StrEnum):
    """Account role. Fixed at registration and never changed (FR-M1-10)."""

    PATIENT = "patient"
    DOCTOR = "doctor"
    CARETAKER = "caretaker"

    @property
    def is_member(self) -> bool:
        """Doctors and caretakers reach patient data only through a care link."""
        return self is not Role.PATIENT


class LinkStatus(StrEnum):
    """Care link states (SRDS Fig 5.31)."""

    PENDING = "pending"
    ACTIVE = "active"
    DECLINED = "declined"
    ENDED = "ended"


class DataType(StrEnum):
    """Kinds of patient data governed by the access matrix (SRDS Table 2.2)."""

    TEXT_NOTE = "text_note"
    VOICE_NOTE = "voice_note"
    PHOTO = "photo"
    CONSULTATION_TRANSCRIPT = "consultation_transcript"
    CARE_NOTE = "care_note"
    HEALTH_READING = "health_reading"
    READING_REPORT = "reading_report"
    REMINDER = "reminder"


class Action(StrEnum):
    """Operations an actor can attempt on patient data."""

    CREATE = "create"
    VIEW = "view"
    EDIT = "edit"
    DELETE = "delete"
    COMPLETE = "complete"
    SEARCH = "search"
    ASK = "ask"


class Relationship(StrEnum):
    """How the actor relates to the patient whose data is requested."""

    OWNER = "owner"
    ACTIVE_LINK = "active_link"
    NO_ACTIVE_LINK = "no_active_link"


class MemoryType(StrEnum):
    """All five stored memory types (PRD §5.4, §7.2, FR-M3-15)."""

    TEXT_NOTE = "text_note"
    VOICE_NOTE = "voice_note"
    PHOTO = "photo"
    CONSULTATION_TRANSCRIPT = "consultation_transcript"
    CARE_NOTE = "care_note"

    @property
    def data_type(self) -> DataType:
        """Map a memory type to its access-policy DataType."""
        return DataType(self.value)

    @property
    def is_consultation_record(self) -> bool:
        """True for records that display author name + role (FR-M3-23) and feed Q&A."""
        return self in {MemoryType.CONSULTATION_TRANSCRIPT, MemoryType.CARE_NOTE}


class MemoryStatus(StrEnum):
    """Processing status of every saved memory (SRDS Fig 5.28, FR-M3-17)."""

    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"

"""Domain errors raised by services and mapped to the API error format in one place.

Each error carries a closed `ErrorCode` (PRD §8) and a plain-English message
that is safe to show to the user. Messages never contain internal details.
"""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    EMAIL_NOT_VERIFIED = "EMAIL_NOT_VERIFIED"
    ACCESS_DENIED = "ACCESS_DENIED"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    CONSENT_REQUIRED = "CONSENT_REQUIRED"
    RATE_LIMITED = "RATE_LIMITED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    UNSUPPORTED_MEDIA = "UNSUPPORTED_MEDIA"
    AI_UNAVAILABLE = "AI_UNAVAILABLE"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    INTERNAL = "INTERNAL"


class Messages:
    """Standard user-facing texts (PRD §21). Keep wording exact."""

    ACCESS_DENIED = "You do not have access to this information."
    NOT_FOUND = "The requested information was not found."
    UNAUTHENTICATED = "Your session has ended. Please log in again."
    INVALID_CREDENTIALS = "The email address or password is not correct."
    EMAIL_NOT_VERIFIED = "Please verify your email address before logging in."
    EMAIL_ALREADY_REGISTERED = "An account with this email address already exists."
    PASSWORD_RESET_SENT = (
        "If an account with this email address exists, a password reset link was sent."  # noqa: S105
    )
    LINK_REQUEST_SENT = "If this email address belongs to a Patient account, the request was sent."
    LINK_ALREADY_EXISTS = "A care link request or active link already exists with this patient."
    VALIDATION = "Some of the information entered is not valid. Please check and try again."
    RATE_LIMITED = "Too many requests. Please wait a moment and try again."
    PAYLOAD_TOO_LARGE = "The file or request is too large."
    UNSUPPORTED_MEDIA = "This file type is not supported."
    NO_SPEECH_RECOGNIZED = (
        "No speech was recognized in the recording. Please speak clearly in English and try again."
    )
    AI_UNAVAILABLE = "The speech or search service is temporarily unavailable. Please try again."
    INTERNAL = "Something went wrong. Please try again."
    SERVICE_UNAVAILABLE = "The service is not available right now. Please try again later."


class DomainError(Exception):
    """Base class for expected, user-presentable errors."""

    code: ErrorCode = ErrorCode.INTERNAL
    default_message: str = Messages.INTERNAL

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationFailedError(DomainError):
    code = ErrorCode.VALIDATION_ERROR
    default_message = Messages.VALIDATION


class UnauthenticatedError(DomainError):
    code = ErrorCode.UNAUTHENTICATED
    default_message = Messages.UNAUTHENTICATED


class EmailNotVerifiedError(DomainError):
    code = ErrorCode.EMAIL_NOT_VERIFIED
    default_message = Messages.EMAIL_NOT_VERIFIED


class AccessDeniedError(DomainError):
    code = ErrorCode.ACCESS_DENIED
    default_message = Messages.ACCESS_DENIED


class NotFoundError(DomainError):
    """Also used for 'not yours' on direct id lookups so existence is not revealed."""

    code = ErrorCode.NOT_FOUND
    default_message = Messages.NOT_FOUND


class ConflictError(DomainError):
    code = ErrorCode.CONFLICT


class RateLimitedError(DomainError):
    code = ErrorCode.RATE_LIMITED
    default_message = Messages.RATE_LIMITED


class PayloadTooLargeError(DomainError):
    code = ErrorCode.PAYLOAD_TOO_LARGE
    default_message = Messages.PAYLOAD_TOO_LARGE


class UnsupportedMediaError(DomainError):
    code = ErrorCode.UNSUPPORTED_MEDIA
    default_message = Messages.UNSUPPORTED_MEDIA


class NoSpeechRecognizedError(ValidationFailedError):
    """Raised when an audio clip contains silence or no recognizable English speech (FR-M4-05)."""

    default_message = Messages.NO_SPEECH_RECOGNIZED


class AiUnavailableError(DomainError):
    code = ErrorCode.AI_UNAVAILABLE
    default_message = Messages.AI_UNAVAILABLE


class InvalidTransitionError(ConflictError):
    """A state machine refused a transition (e.g. accepting an ended link)."""

    default_message = "This action is no longer possible."

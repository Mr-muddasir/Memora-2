"""Structured JSON logging with content scrubbing (FR-BE-10, NFR-SEC-13).

Logs must never contain memory text, transcripts, questions, readings, tokens
or email addresses. Two layers of protection:
1. Values under sensitive keys are replaced with "[REDACTED]".
2. Every string is scanned for emails, bearer tokens and JWTs.
User ids are logged only as a salted hash (`hash_user_id`).
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import sys
from collections.abc import Mapping, MutableMapping
from typing import Any
from uuid import UUID

import structlog

from app.common.request_context import get_request_id

REDACTED = "[REDACTED]"

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "new_password",
        "token",
        "access_token",
        "refresh_token",
        "authorization",
        "cookie",
        "email",
        "new_email",
        "text",
        "transcript",
        "question",
        "answer",
        "note",
        "title",
        "value1",
        "value2",
        "systolic",
        "diastolic",
        "glucose",
        "content",
        "body",
        "passage",
        "passages",
        "prompt",
        "name",
        "place_label",
        "search_text",
        "fcm_token",
        "api_key",
        "secret",
        "service_key",
    }
)

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_BEARER = re.compile(r"(?i)bearer\s+[A-Za-z0-9\-._~+/]+=*")
_JWT = re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")

_hash_salt: bytes = b""


def scrub_text(value: str) -> str:
    """Mask emails, bearer tokens and JWTs inside a free-text string."""
    value = _JWT.sub("[JWT]", value)
    value = _BEARER.sub("Bearer [REDACTED]", value)
    return _EMAIL.sub("[EMAIL]", value)


def scrub_value(value: Any, key: str | None = None) -> Any:
    """Recursively redact a log value. Sensitive keys lose their value entirely."""
    if key is not None and key.lower() in SENSITIVE_KEYS:
        return REDACTED
    if isinstance(value, str):
        return scrub_text(value)
    if isinstance(value, Mapping):
        return {k: scrub_value(v, str(k)) for k, v in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [scrub_value(item) for item in value]
    return value


def _scrub_processor(
    _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    return {
        key: scrub_value(value, key) if key != "event" else scrub_text(str(value))
        for key, value in event_dict.items()
    }


def _add_request_id(
    _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    request_id = get_request_id()
    if request_id:
        event_dict.setdefault("request_id", request_id)
    return event_dict


def hash_user_id(user_id: UUID | str) -> str:
    """Stable, non-reversible id for logs (HMAC-SHA256 with the configured salt)."""
    digest = hmac.new(_hash_salt, str(user_id).encode(), hashlib.sha256).hexdigest()
    return digest[:16]


def configure_logging(level: str, hash_salt: str) -> None:
    """Configure structlog and route stdlib logging (uvicorn, sqlalchemy) through it."""
    global _hash_salt  # noqa: PLW0603  # set once at startup, read-only afterwards
    _hash_salt = hash_salt.encode()

    shared: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        _add_request_id,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.format_exc_info,
        _scrub_processor,
    ]
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Our own access log replaces uvicorn's, which would print raw paths and queries.
    logging.getLogger("uvicorn.access").disabled = True


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    logger: structlog.stdlib.BoundLogger = structlog.stdlib.get_logger(name)
    return logger

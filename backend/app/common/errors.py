"""One JSON error format for every API error (FR-BE-09, PRD §8).

    {"error": {"code": "...", "message": "...", "request_id": "...", "details": [...]}}

Stack traces and internal messages are never returned to clients.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.common.logging import get_logger
from app.common.request_context import get_request_id
from app.domain.errors import DomainError, ErrorCode, Messages

_log = get_logger(__name__)

HTTP_STATUS = MappingProxyType(
    {
        ErrorCode.VALIDATION_ERROR: 422,
        ErrorCode.UNAUTHENTICATED: 401,
        ErrorCode.EMAIL_NOT_VERIFIED: 403,
        ErrorCode.ACCESS_DENIED: 403,
        ErrorCode.CONSENT_REQUIRED: 403,
        ErrorCode.NOT_FOUND: 404,
        ErrorCode.CONFLICT: 409,
        ErrorCode.PAYLOAD_TOO_LARGE: 413,
        ErrorCode.UNSUPPORTED_MEDIA: 415,
        ErrorCode.RATE_LIMITED: 429,
        ErrorCode.INTERNAL: 500,
        ErrorCode.AI_UNAVAILABLE: 503,
        ErrorCode.SERVICE_UNAVAILABLE: 503,
    }
)

# Framework HTTP errors (unknown route, wrong method, ...) mapped to our codes.
_HTTP_EXCEPTION_CODES = MappingProxyType(
    {
        401: (ErrorCode.UNAUTHENTICATED, Messages.UNAUTHENTICATED),
        403: (ErrorCode.ACCESS_DENIED, Messages.ACCESS_DENIED),
        404: (ErrorCode.NOT_FOUND, Messages.NOT_FOUND),
        405: (ErrorCode.NOT_FOUND, Messages.NOT_FOUND),
        413: (ErrorCode.PAYLOAD_TOO_LARGE, Messages.PAYLOAD_TOO_LARGE),
        415: (ErrorCode.UNSUPPORTED_MEDIA, Messages.UNSUPPORTED_MEDIA),
        429: (ErrorCode.RATE_LIMITED, Messages.RATE_LIMITED),
    }
)


def error_body(
    code: ErrorCode, message: str, details: list[dict[str, str]] | None = None
) -> dict[str, Any]:
    """Build the error envelope, including the current request id."""
    error: dict[str, Any] = {"code": code.value, "message": message, "request_id": get_request_id()}
    if details:
        error["details"] = details
    return {"error": error}


def error_response(
    code: ErrorCode,
    message: str,
    details: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Create a `JSONResponse` with the mapped HTTP status code and standard error JSON."""
    return JSONResponse(
        status_code=HTTP_STATUS[code], content=error_body(code, message, details), headers=headers
    )


def _validation_details(exc: RequestValidationError) -> list[dict[str, str]]:
    """Field path + issue for each problem. Input values are never echoed back."""
    details = []
    for err in exc.errors():
        location = ".".join(str(part) for part in err.get("loc", ()) if part != "body")
        details.append({"field": location or "request", "issue": str(err.get("msg", "invalid"))})
    return details


async def _on_domain_error(_request: Request, exc: Exception) -> JSONResponse:
    """Translate any `DomainError` raised in services/domain into its HTTP status & JSON."""
    assert isinstance(exc, DomainError)  # noqa: S101  # registered only for DomainError
    _log.info("domain_error", code=exc.code.value)
    return error_response(exc.code, exc.message)


async def _on_validation_error(_request: Request, exc: Exception) -> JSONResponse:
    """Convert FastAPI/Pydantic 422 validation errors into our standard error envelope."""
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    details = _validation_details(exc)
    _log.info("validation_error", fields=[d["field"] for d in details])
    return error_response(ErrorCode.VALIDATION_ERROR, Messages.VALIDATION, details)


async def _on_http_exception(_request: Request, exc: Exception) -> JSONResponse:
    """Convert framework HTTP exceptions (e.g. 404 route not found) into our error envelope."""
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    code, message = _HTTP_EXCEPTION_CODES.get(
        exc.status_code, (ErrorCode.INTERNAL, Messages.INTERNAL)
    )
    return error_response(code, message, headers=getattr(exc, "headers", None))


async def _on_unexpected(_request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler: log full traceback server-side, return generic 500 to client."""
    _log.exception("unhandled_error", error_type=type(exc).__name__)
    return error_response(ErrorCode.INTERNAL, Messages.INTERNAL)


def register_error_handlers(app: FastAPI) -> None:
    """Attach all four exception handlers to the FastAPI app instance."""
    app.add_exception_handler(DomainError, _on_domain_error)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(StarletteHTTPException, _on_http_exception)
    app.add_exception_handler(Exception, _on_unexpected)

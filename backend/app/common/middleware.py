"""Pure ASGI middleware: request id + access log, body size cap, security headers.

Written as raw ASGI (not BaseHTTPMiddleware) so request bodies are streamed,
not buffered, and so limits apply before any route code runs.
"""

from __future__ import annotations

import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.common.errors import error_response
from app.common.logging import get_logger
from app.common.request_context import new_request_id, set_request_id
from app.domain.errors import ErrorCode, Messages

_log = get_logger("memora.access")


class RequestContextMiddleware:
    """Assigns a request id, echoes it in `X-Request-ID`, and logs one access line.

    The access line uses the route template (e.g. `/api/v1/memories/{memory_id}`),
    never the raw path or query string, so no user content reaches the logs.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = new_request_id(Headers(scope=scope).get("x-request-id"))
        set_request_id(request_id)
        started = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            route = scope.get("route")
            _log.info(
                "request",
                method=scope["method"],
                route=getattr(route, "path", "unmatched"),
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )


class _BodyTooLargeError(Exception):
    pass


class BodySizeLimitMiddleware:
    """Rejects bodies larger than `max_bytes` with 413, whether or not
    Content-Length is sent (chunked uploads are counted as they stream)."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = Headers(scope=scope).get("content-length")
        if declared is not None and (not declared.isdigit() or int(declared) > self.max_bytes):
            await self._reject(scope, receive, send)
            return

        received = 0
        response_started = False

        async def counting_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _BodyTooLargeError
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, tracking_send)
        except _BodyTooLargeError:
            if response_started:
                raise
            await self._reject(scope, receive, send)

    @staticmethod
    async def _reject(scope: Scope, receive: Receive, send: Send) -> None:
        response = error_response(ErrorCode.PAYLOAD_TOO_LARGE, Messages.PAYLOAD_TOO_LARGE)
        await response(scope, receive, send)


class SecurityHeadersMiddleware:
    """Adds conservative security headers to every response.

    HSTS is only sent when `hsts` is True (production behind HTTPS).
    """

    _BASE_HEADERS: tuple[tuple[str, str], ...] = (
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "DENY"),
        ("Referrer-Policy", "no-referrer"),
        ("Cache-Control", "no-store"),
        ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"),
    )

    def __init__(self, app: ASGIApp, *, hsts: bool) -> None:
        self.app = app
        self.headers: list[tuple[str, str]] = list(self._BASE_HEADERS)
        if hsts:
            self.headers.append(
                ("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
            )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or _is_docs_path(scope):
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in self.headers:
                    headers.setdefault(name, value)
            await send(message)

        await self.app(scope, receive, send_with_headers)


def _is_docs_path(scope: Scope) -> bool:
    """Interactive docs need scripts; they are disabled in production anyway."""
    path: str = scope.get("path", "")
    return path in {"/docs", "/redoc", "/openapi.json"} or path.startswith("/docs/")

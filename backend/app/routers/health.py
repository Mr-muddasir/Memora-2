"""Health and readiness endpoints (NFR-AVAIL-01, NFR-AVAIL-03)."""

from __future__ import annotations

from typing import Protocol

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.common.errors import error_response
from app.domain.errors import ErrorCode, Messages

router = APIRouter(tags=["health"])


class ReadinessChecker(Protocol):
    async def check_readiness(self) -> dict[str, bool]: ...


@router.get("/health")
async def liveness() -> dict[str, str]:
    """Process liveness probe. Always 200 if the event loop is responsive."""
    return {"status": "ok"}


@router.get("/ready", response_model=None)
async def readiness(request: Request) -> JSONResponse | dict[str, object]:
    """Readiness probe checking Postgres, MongoDB and Redis connectivity."""
    checker: ReadinessChecker = request.app.state.readiness_checker
    checks = await checker.check_readiness()
    if all(checks.values()):
        return {"status": "ready", "checks": checks}
    return error_response(ErrorCode.SERVICE_UNAVAILABLE, Messages.SERVICE_UNAVAILABLE)

"""Health and readiness endpoints (NFR-AVAIL-01, NFR-AVAIL-03).

Provides two lightweight operational probes used by load balancers and container
orchestrators: `/health` checks that the API process is alive, while `/ready`
verifies connectivity to all backing datastores.
"""

from __future__ import annotations

from typing import Protocol

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.common.errors import error_response
from app.domain.errors import ErrorCode, Messages

router = APIRouter(tags=["health"])


class ReadinessChecker(Protocol):
    """Contract for checking whether all required backing services are reachable."""

    async def check_readiness(self) -> dict[str, bool]: ...


@router.get("/health")
async def liveness() -> dict[str, str]:
    """Process liveness probe. Always 200 if the event loop is responsive."""
    # No external I/O here so a datastore hiccup doesn't falsely kill the container.
    return {"status": "ok"}


@router.get("/ready", response_model=None)
async def readiness(request: Request) -> JSONResponse | dict[str, object]:
    """Readiness probe checking Postgres, MongoDB and Redis connectivity."""
    # Retrieve the readiness checker wired at startup and ping each dependency.
    checker: ReadinessChecker = request.app.state.readiness_checker
    checks = await checker.check_readiness()
    # Only report ready (200) if every dependency succeeded; otherwise return 503.
    if all(checks.values()):
        return {"status": "ready", "checks": checks}
    return error_response(ErrorCode.SERVICE_UNAVAILABLE, Messages.SERVICE_UNAVAILABLE)

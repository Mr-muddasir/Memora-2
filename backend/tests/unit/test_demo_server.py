"""Verify the local demo server boots and all 3 dummy accounts can log in."""

from __future__ import annotations

import httpx
import pytest
from asgi_lifespan import LifespanManager

from app.common.clock import SystemClock
from scripts.run_demo import DEMO_ACCOUNTS, create_demo_app


@pytest.mark.asyncio
async def test_demo_server_seeds_pre_verified_accounts_and_sample_data() -> None:
    app = create_demo_app()
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        # Preflight CORS from arbitrary localhost Flutter Web port must succeed
        preflight = await client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://localhost:55548",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == "http://localhost:55548"

        tokens_by_role: dict[str, str] = {}
        ids_by_role: dict[str, str] = {}

        for _name, email, password, role in DEMO_ACCOUNTS:
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": password},
            )
            assert login.status_code == 200
            body = login.json()
            assert body["profile"]["role"] == role.value
            tokens_by_role[role.value] = body["tokens"]["access_token"]
            ids_by_role[role.value] = body["profile"]["user_id"]

        p_headers = {"Authorization": f"Bearer {tokens_by_role['patient']}"}
        memories = await client.get(
            f"/api/v1/patients/{ids_by_role['patient']}/memories", headers=p_headers
        )
        assert memories.status_code == 200
        assert len(memories.json()["items"]) == 3

        search = await client.post(
            "/api/v1/search", json={"text": "Where are my keys?"}, headers=p_headers
        )
        assert search.status_code == 200
        assert search.json()["kind"] == "item_answer"
        assert search.json()["latest"]["place_label"] == "kitchen shelf"


def test_demo_server_uses_live_system_clock() -> None:
    app = create_demo_app()
    assert isinstance(app.state.test_clock, SystemClock)

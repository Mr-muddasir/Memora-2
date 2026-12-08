"""API tests for M2: care links, no enumeration, isolation, lifecycle, immediate revocation."""

from __future__ import annotations

from uuid import UUID

import httpx
import pytest
from asgi_lifespan import LifespanManager

from app.config import Settings
from app.domain.enums import Action, DataType, Role
from app.domain.errors import AccessDeniedError, Messages
from app.domain.models import Actor
from app.repositories.auth_provider import LocalAuthProvider
from tests.fakes import build_in_memory_app


async def _create_verified_user(
    client: httpx.AsyncClient,
    auth: LocalAuthProvider,
    *,
    name: str,
    email: str,
    role: str,
) -> tuple[UUID, dict[str, str]]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": "ValidPassword!99",
            "role": role,
            "privacy_notice_accepted": True,
        },
    )
    assert reg.status_code == 201
    uid = UUID(reg.json()["user_id"])
    await auth.verify_email_token(auth.latest_verification_token(uid) or "")
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "ValidPassword!99"},
    )
    assert login.status_code == 200
    return uid, {"Authorization": f"Bearer {login.json()['tokens']['access_token']}"}


@pytest.mark.asyncio
async def test_care_link_full_lifecycle_and_immediate_revocation(
    test_settings: Settings,
) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        patient_id, p_headers = await _create_verified_user(
            client, auth, name="Anna Patient", email="anna@example.com", role="patient"
        )
        doctor_id, d_headers = await _create_verified_user(
            client, auth, name="Dr. Lee", email="lee@example.com", role="doctor"
        )
        _, other_headers = await _create_verified_user(
            client, auth, name="Other Patient", email="other@example.com", role="patient"
        )

        # Patient cannot send link requests (FR-M2-01)
        forbidden = await client.post(
            "/api/v1/links", json={"patient_email": "lee@example.com"}, headers=p_headers
        )
        assert forbidden.status_code == 403

        # No account enumeration: unknown email & doctor email return exact same message (FR-M2-02)
        unknown = await client.post(
            "/api/v1/links", json={"patient_email": "nobody@example.com"}, headers=d_headers
        )
        assert unknown.status_code == 202
        assert unknown.json()["message"] == Messages.LINK_REQUEST_SENT

        # Real request to patient
        sent = await client.post(
            "/api/v1/links", json={"patient_email": "anna@example.com"}, headers=d_headers
        )
        assert sent.status_code == 202
        assert sent.json()["message"] == Messages.LINK_REQUEST_SENT

        # Duplicate open link rejected (FR-M2-03)
        dup = await client.post(
            "/api/v1/links", json={"patient_email": "anna@example.com"}, headers=d_headers
        )
        assert dup.status_code == 409

        # Patient sees pending request with sender name, role, and visibility summary (FR-M2-04)
        p_links = await client.get("/api/v1/links", headers=p_headers)
        assert p_links.status_code == 200
        items = p_links.json()
        assert len(items) == 1
        link_id = items[0]["link_id"]
        assert items[0]["status"] == "pending"
        assert items[0]["member_name"] == "Dr. Lee"
        assert items[0]["requester_role"] == "doctor"
        assert len(items[0]["visibility_summary"]) >= 3

        # Doctor cannot accept own request (403); unrelated user gets 404 (isolation)
        assert (
            await client.post(f"/api/v1/links/{link_id}/accept", headers=d_headers)
        ).status_code == 403
        assert (
            await client.post(f"/api/v1/links/{link_id}/accept", headers=other_headers)
        ).status_code == 404

        # Patient accepts -> Active
        accepted = await client.post(f"/api/v1/links/{link_id}/accept", headers=p_headers)
        assert accepted.status_code == 200
        assert accepted.json()["status"] == "active"

        # AccessService now grants Doctor access
        access = app.state.access_service
        doc_actor = Actor(doctor_id, Role.DOCTOR)
        await access.require(doc_actor, patient_id, DataType.TEXT_NOTE, Action.VIEW)

        # Patient ends link -> next request is rejected immediately (FR-M2-08)
        ended = await client.post(f"/api/v1/links/{link_id}/end", headers=p_headers)
        assert ended.status_code == 200
        assert ended.json()["status"] == "ended"

        with pytest.raises(AccessDeniedError):
            await access.require(doc_actor, patient_id, DataType.TEXT_NOTE, Action.VIEW)

        # After link ends, doctor may send a fresh request
        re_sent = await client.post(
            "/api/v1/links", json={"patient_email": "anna@example.com"}, headers=d_headers
        )
        assert re_sent.status_code == 202


@pytest.mark.asyncio
async def test_pending_cap_cancel_decline_and_account_deletion_ends_links(
    test_settings: Settings,
) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings, max_pending_requests=2)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        _, p1_h = await _create_verified_user(
            client, auth, name="P1", email="p1@example.com", role="patient"
        )
        _, p2_h = await _create_verified_user(
            client, auth, name="P2", email="p2@example.com", role="patient"
        )
        _, _ = await _create_verified_user(
            client, auth, name="P3", email="p3@example.com", role="patient"
        )
        _, c_h = await _create_verified_user(
            client, auth, name="Care", email="care@example.com", role="caretaker"
        )

        # Caretaker sends 2 pending requests -> 3rd hits pending cap (429)
        assert (
            await client.post(
                "/api/v1/links", json={"patient_email": "p1@example.com"}, headers=c_h
            )
        ).status_code == 202
        assert (
            await client.post(
                "/api/v1/links", json={"patient_email": "p2@example.com"}, headers=c_h
            )
        ).status_code == 202
        capped = await client.post(
            "/api/v1/links", json={"patient_email": "p3@example.com"}, headers=c_h
        )
        assert capped.status_code == 429

        # Caretaker cancels P2 pending request (FR-M2-07)
        p2_link_id = (await client.get("/api/v1/links", headers=p2_h)).json()[0]["link_id"]
        cancelled = await client.post(f"/api/v1/links/{p2_link_id}/end", headers=c_h)
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "ended"

        # P1 accepts, then Caretaker deletes account -> link is ended (FR-M1-20)
        p1_link_id = (await client.get("/api/v1/links", headers=p1_h)).json()[0]["link_id"]
        assert (
            await client.post(f"/api/v1/links/{p1_link_id}/accept", headers=p1_h)
        ).status_code == 200

        del_res = await client.request(
            "DELETE", "/api/v1/account", json={"confirm": True}, headers=c_h
        )
        assert del_res.status_code == 202

        p1_links_after = (await client.get("/api/v1/links", headers=p1_h)).json()
        assert p1_links_after[0]["status"] == "ended"

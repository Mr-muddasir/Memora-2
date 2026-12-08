"""API & security tests for Phase 2: M3 memory capture/retry/delete & M10 filters/paging."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

import httpx
import pytest
from asgi_lifespan import LifespanManager

from app.ai.fakes import FakeSemanticIndex
from app.config import Settings
from app.repositories.auth_provider import LocalAuthProvider
from tests.fakes import InMemoryPassageRepository, build_in_memory_app


async def _register_and_login(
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
            "password": "StrongPassword!99",
            "role": role,
            "privacy_notice_accepted": True,
        },
    )
    assert reg.status_code == 201
    uid = UUID(reg.json()["user_id"])
    await auth.verify_email_token(auth.latest_verification_token(uid) or "")
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!99"},
    )
    assert login.status_code == 200
    return uid, {"Authorization": f"Bearer {login.json()['tokens']['access_token']}"}


async def _link_member(
    client: httpx.AsyncClient,
    patient_email: str,
    patient_headers: dict[str, str],
    member_headers: dict[str, str],
) -> str:
    res = await client.post(
        "/api/v1/links", json={"patient_email": patient_email}, headers=member_headers
    )
    assert res.status_code == 202
    pending = [
        item
        for item in (await client.get("/api/v1/links", headers=patient_headers)).json()
        if item["status"] == "pending"
    ]
    link_id = str(pending[0]["link_id"])
    acc = await client.post(f"/api/v1/links/{link_id}/accept", headers=patient_headers)
    assert acc.status_code == 200
    return link_id


@pytest.mark.asyncio
async def test_text_note_transcript_txt_upload_validation_failure_and_retry(
    test_settings: Settings,
) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        patient_id, p_h = await _register_and_login(
            client, auth, name="Anna", email="anna@example.com", role="patient"
        )
        fake_index: FakeSemanticIndex = app.state.semantic_index
        passages_repo: InMemoryPassageRepository = app.state.test_passages

        # Empty or whitespace-only text rejected (FR-M3-02)
        empty = await client.post("/api/v1/memories/text", json={"text": "   \n\t  "}, headers=p_h)
        assert empty.status_code == 422

        # Save first: returns 202 with initial status "processing", then job marks "ready"
        created = await client.post(
            "/api/v1/memories/text",
            json={"text": "My reading glasses are in the blue drawer."},
            headers=p_h,
        )
        assert created.status_code == 202
        note_id = UUID(created.json()["memory_id"])
        assert created.json()["status"] == "processing"

        fetched = await client.get(f"/api/v1/memories/{note_id}", headers=p_h)
        assert fetched.status_code == 200
        assert fetched.json()["status"] == "ready"
        assert fake_index.count_for_memory(patient_id, note_id) == 1

        # Retrying a Ready memory is rejected with 409
        assert (
            await client.post(f"/api/v1/memories/{note_id}/retry", headers=p_h)
        ).status_code == 409

        # .txt upload validation: wrong extension & binary bytes rejected before AI (FR-M3-12)
        bad_ext = await client.post(
            "/api/v1/memories/transcript",
            files={"file": ("visit.pdf", b"hello", "application/pdf")},
            headers=p_h,
        )
        assert bad_ext.status_code == 415

        bad_bin = await client.post(
            "/api/v1/memories/transcript",
            files={"file": ("visit.txt", b"hello\x00world", "text/plain")},
            headers=p_h,
        )
        assert bad_bin.status_code == 415

        # Valid .txt transcript upload succeeds
        txt_ok = await client.post(
            "/api/v1/memories/transcript",
            files={
                "file": (
                    "visit.txt",
                    b"Doctor advised taking blood pressure every morning before breakfast.",
                    "text/plain",
                )
            },
            headers=p_h,
        )
        assert txt_ok.status_code == 202
        tr_id = UUID(txt_ok.json()["memory_id"])
        assert (await client.get(f"/api/v1/memories/{tr_id}", headers=p_h)).json()[
            "status"
        ] == "ready"

        # When AI adapter raises, memory stays saved as Failed, and retry works (PRD §15.3)
        fake_index.should_fail = True
        failed_create = await client.post(
            "/api/v1/memories/text",
            json={"text": "Saved safely even during AI outage."},
            headers=p_h,
        )
        assert failed_create.status_code == 202
        fail_id = UUID(failed_create.json()["memory_id"])
        failed_doc = (await client.get(f"/api/v1/memories/{fail_id}", headers=p_h)).json()
        assert failed_doc["status"] == "failed"
        assert failed_doc["text"] == "Saved safely even during AI outage."

        fake_index.should_fail = False
        retried = await client.post(f"/api/v1/memories/{fail_id}/retry", headers=p_h)
        assert retried.status_code == 202
        assert retried.json()["status"] == "ready"
        assert fake_index.count_for_memory(patient_id, fail_id) == 1

        # Deleting a memory removes document, passages and index entries (FR-M3-21, FR-M5-02)
        del_res = await client.delete(f"/api/v1/memories/{note_id}", headers=p_h)
        assert del_res.status_code == 202
        assert (await client.get(f"/api/v1/memories/{note_id}", headers=p_h)).status_code == 404
        assert fake_index.count_for_memory(patient_id, note_id) == 0
        assert await passages_repo.list_for_memory(patient_id, note_id) == []


@pytest.mark.asyncio
async def test_role_isolation_doctor_own_records_caretaker_matrix_and_doctor_deletion(
    test_settings: Settings,
) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        patient_id, p_h = await _register_and_login(
            client, auth, name="Anna Patient", email="anna@example.com", role="patient"
        )
        _, p2_h = await _register_and_login(
            client, auth, name="Other Patient", email="other@example.com", role="patient"
        )
        _, d1_h = await _register_and_login(
            client, auth, name="Dr. One", email="d1@example.com", role="doctor"
        )
        _, d2_h = await _register_and_login(
            client, auth, name="Dr. Two", email="d2@example.com", role="doctor"
        )
        _, c_h = await _register_and_login(
            client, auth, name="Carl Caretaker", email="carl@example.com", role="caretaker"
        )

        # Unlinked doctor cannot save care note or view memories
        assert (
            await client.post(
                "/api/v1/memories/care-note",
                json={"patient_id": str(patient_id), "text": "Drink water."},
                headers=d1_h,
            )
        ).status_code == 403
        assert (
            await client.get(f"/api/v1/patients/{patient_id}/memories", headers=d1_h)
        ).status_code == 403

        await _link_member(client, "anna@example.com", p_h, d1_h)
        await _link_member(client, "anna@example.com", p_h, d2_h)
        await _link_member(client, "anna@example.com", p_h, c_h)

        # Patient creates a text note; Dr. One creates a care note; Dr. Two creates a transcript
        p_note = (
            await client.post(
                "/api/v1/memories/text", json={"text": "Patient private note"}, headers=p_h
            )
        ).json()
        d1_care = (
            await client.post(
                "/api/v1/memories/care-note",
                json={"patient_id": str(patient_id), "text": "Take walk after lunch."},
                headers=d1_h,
            )
        ).json()
        d2_tr = (
            await client.post(
                "/api/v1/memories/transcript",
                json={"patient_id": str(patient_id), "text": "Dr Two cardiology follow-up."},
                headers=d2_h,
            )
        ).json()
        assert d1_care["author_name"] == "Dr. One"
        assert d1_care["author_role"] == "doctor"

        # Dr. One sees Patient note + own care note, NEVER Dr. Two's transcript (FR-M10-18)
        d1_list = (await client.get(f"/api/v1/patients/{patient_id}/memories", headers=d1_h)).json()
        d1_ids = {item["memory_id"] for item in d1_list["items"]}
        assert p_note["memory_id"] in d1_ids
        assert d1_care["memory_id"] in d1_ids
        assert d2_tr["memory_id"] not in d1_ids
        assert (
            await client.get(f"/api/v1/memories/{d2_tr['memory_id']}", headers=d1_h)
        ).status_code == 404

        # Doctor cannot request voice_note filter (403)
        assert (
            await client.get(
                f"/api/v1/patients/{patient_id}/memories",
                params={"type": "voice_note"},
                headers=d1_h,
            )
        ).status_code == 403

        # Caretaker sees ALL consultation records and NEVER text notes (FR-M8-03/07)
        c_list = (await client.get(f"/api/v1/patients/{patient_id}/memories", headers=c_h)).json()
        c_ids = {item["memory_id"] for item in c_list["items"]}
        assert c_ids == {d1_care["memory_id"], d2_tr["memory_id"]}
        assert (
            await client.get(f"/api/v1/memories/{p_note['memory_id']}", headers=c_h)
        ).status_code == 404
        assert (
            await client.get(
                f"/api/v1/patients/{patient_id}/memories",
                params={"type": "text_note"},
                headers=c_h,
            )
        ).status_code == 403

        # Other patient is completely isolated (403 on list, 404 on direct ID)
        assert (
            await client.get(f"/api/v1/patients/{patient_id}/memories", headers=p2_h)
        ).status_code == 403
        assert (
            await client.get(f"/api/v1/memories/{p_note['memory_id']}", headers=p2_h)
        ).status_code == 404

        # Dr. One can edit own care note; Patient & Dr. Two cannot edit it (FR-M3-20)
        edited = await client.patch(
            f"/api/v1/memories/{d1_care['memory_id']}",
            json={"text": "Take a 15-minute walk after lunch."},
            headers=d1_h,
        )
        assert edited.status_code == 200
        assert edited.json()["text"] == "Take a 15-minute walk after lunch."
        assert (
            await client.patch(
                f"/api/v1/memories/{d1_care['memory_id']}",
                json={"text": "Tamper"},
                headers=d2_h,
            )
        ).status_code == 404
        assert (
            await client.patch(
                f"/api/v1/memories/{d1_care['memory_id']}",
                json={"text": "Tamper"},
                headers=p_h,
            )
        ).status_code == 404

        # When Dr. One deletes their account, the care note stays with the Patient (FR-M1-19)
        del_doc = await client.request(
            "DELETE", "/api/v1/account", json={"confirm": True}, headers=d1_h
        )
        assert del_doc.status_code == 202
        still_there = await client.get(f"/api/v1/memories/{d1_care['memory_id']}", headers=p_h)
        assert still_there.status_code == 200
        assert still_there.json()["text"] == "Take a 15-minute walk after lunch."


@pytest.mark.asyncio
async def test_combined_filters_and_cursor_pagination(test_settings: Settings) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        patient_id, p_h = await _register_and_login(
            client, auth, name="Anna", email="anna@example.com", role="patient"
        )
        clock = app.state.test_clock
        t0 = clock.now()

        created_ids: list[str] = []
        for idx in range(5):
            clock.set(t0 + timedelta(minutes=idx))
            endpoint = "/api/v1/memories/text" if idx % 2 == 0 else "/api/v1/memories/transcript"
            res = await client.post(endpoint, json={"text": f"Entry {idx}"}, headers=p_h)
            assert res.status_code == 202
            created_ids.append(res.json()["memory_id"])

        # Cursor pagination: limit=2 -> 3 pages newest-first
        p1 = (
            await client.get(
                f"/api/v1/patients/{patient_id}/memories", params={"limit": 2}, headers=p_h
            )
        ).json()
        assert [m["memory_id"] for m in p1["items"]] == [created_ids[4], created_ids[3]]
        assert p1["next_cursor"] is not None

        p2 = (
            await client.get(
                f"/api/v1/patients/{patient_id}/memories",
                params={"limit": 2, "cursor": p1["next_cursor"]},
                headers=p_h,
            )
        ).json()
        assert [m["memory_id"] for m in p2["items"]] == [created_ids[2], created_ids[1]]

        p3 = (
            await client.get(
                f"/api/v1/patients/{patient_id}/memories",
                params={"limit": 2, "cursor": p2["next_cursor"]},
                headers=p_h,
            )
        ).json()
        assert [m["memory_id"] for m in p3["items"]] == [created_ids[0]]
        assert p3["next_cursor"] is None

        # Combined AND filter: type=text_note AND date_from / date_to
        filtered = (
            await client.get(
                f"/api/v1/patients/{patient_id}/memories",
                params={
                    "type": "text_note",
                    "date_from": (t0 + timedelta(minutes=1)).isoformat(),
                    "date_to": (t0 + timedelta(minutes=3)).isoformat(),
                },
                headers=p_h,
            )
        ).json()
        assert [m["memory_id"] for m in filtered["items"]] == [created_ids[2]]

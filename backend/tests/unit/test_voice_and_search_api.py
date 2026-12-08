"""API & security tests for Phase 3: voice notes (M3/M4) and unified search (M5)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from asgi_lifespan import LifespanManager

from app.ai.fakes import FakeSpeechRecognizer
from app.config import Settings
from app.repositories.auth_provider import LocalAuthProvider
from app.services.search import ItemSighting
from tests.fakes import InMemoryItemSightingLookup, build_in_memory_app

_SAMPLE_WAV = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00data\x00\x00\x00\x00"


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
) -> None:
    await client.post(
        "/api/v1/links", json={"patient_email": patient_email}, headers=member_headers
    )
    pending = (await client.get("/api/v1/links", headers=patient_headers)).json()
    link_id = pending[0]["link_id"]
    await client.post(f"/api/v1/links/{link_id}/accept", headers=patient_headers)


@pytest.mark.asyncio
async def test_voice_note_upload_playback_isolation_no_speech_retry_and_transcript_edit(
    test_settings: Settings,
) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        _, p_h = await _register_and_login(
            client, auth, name="Anna", email="anna@example.com", role="patient"
        )
        _, p2_h = await _register_and_login(
            client, auth, name="Bob", email="bob@example.com", role="patient"
        )
        _, d_h = await _register_and_login(
            client, auth, name="Dr. Lee", email="lee@example.com", role="doctor"
        )
        _, c_h = await _register_and_login(
            client, auth, name="Carl", email="carl@example.com", role="caretaker"
        )
        await _link_member(client, "anna@example.com", p_h, d_h)
        await _link_member(client, "anna@example.com", p_h, c_h)

        speech: FakeSpeechRecognizer = app.state.test_speech
        speech.default_text = "Remember to water the rosemary plant on Sunday."

        # Fake image disguised as .wav rejected by magic bytes (NFR-SEC-11)
        bad_audio = await client.post(
            "/api/v1/memories/voice",
            files={"file": ("note.wav", b"\x89PNG\r\n\x1a\nfakeimagebytes", "audio/wav")},
            headers=p_h,
        )
        assert bad_audio.status_code == 415

        # Over-duration (> 300s) rejected (FR-M3-05)
        too_long = await client.post(
            "/api/v1/memories/voice",
            files={"file": ("note.wav", _SAMPLE_WAV, "audio/wav")},
            data={"duration_s": "305"},
            headers=p_h,
        )
        assert too_long.status_code == 413

        # Valid voice note saved first (202 processing), then transcribed & indexed
        created = await client.post(
            "/api/v1/memories/voice",
            files={"file": ("note.wav", _SAMPLE_WAV, "audio/wav")},
            data={"duration_s": "8.5"},
            headers=p_h,
        )
        assert created.status_code == 202
        vid = created.json()["memory_id"]
        assert created.json()["has_audio"] is True

        detail = (await client.get(f"/api/v1/memories/{vid}", headers=p_h)).json()
        assert detail["status"] == "ready"
        assert detail["transcript"] == "Remember to water the rosemary plant on Sunday."

        # Original audio playable by Patient owner ONLY (FR-M3-06, Table 2.2)
        audio_res = await client.get(f"/api/v1/memories/{vid}/audio", headers=p_h)
        assert audio_res.status_code == 200
        assert audio_res.content == _SAMPLE_WAV
        for forbidden_headers in (d_h, c_h, p2_h):
            assert (
                await client.get(f"/api/v1/memories/{vid}/audio", headers=forbidden_headers)
            ).status_code == 404

        # Patient corrects wrong transcription -> re-indexes edited transcript (FR-M3-19)
        edited = await client.patch(
            f"/api/v1/memories/{vid}",
            json={"transcript": "Remember to water the lavender plant on Sunday."},
            headers=p_h,
        )
        assert edited.status_code == 200
        assert edited.json()["transcript"] == "Remember to water the lavender plant on Sunday."
        assert edited.json()["status"] == "ready"

        # No speech recognized -> Failed with NO_SPEECH, audio kept, retry works (FR-M4-05)
        speech.no_speech = True
        silent = await client.post(
            "/api/v1/memories/voice",
            files={"file": ("silent.wav", _SAMPLE_WAV, "audio/wav")},
            headers=p_h,
        )
        sid = silent.json()["memory_id"]
        silent_detail = (await client.get(f"/api/v1/memories/{sid}", headers=p_h)).json()
        assert silent_detail["status"] == "failed"
        assert silent_detail["error_code"] == "NO_SPEECH"
        assert (await client.get(f"/api/v1/memories/{sid}/audio", headers=p_h)).status_code == 200

        speech.no_speech = False
        speech.default_text = "Spoken clearly on retry."
        retried = await client.post(f"/api/v1/memories/{sid}/retry", headers=p_h)
        assert retried.status_code == 202
        assert retried.json()["status"] == "ready"
        assert retried.json()["transcript"] == "Spoken clearly on retry."


@pytest.mark.asyncio
async def test_unified_search_semantic_isolation_voice_query_and_item_answers(
    test_settings: Settings,
) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        p1_id, p1_h = await _register_and_login(
            client, auth, name="Anna", email="anna@example.com", role="patient"
        )
        _, p2_h = await _register_and_login(
            client, auth, name="Bob", email="bob@example.com", role="patient"
        )
        _, d_h = await _register_and_login(
            client, auth, name="Dr. Lee", email="lee@example.com", role="doctor"
        )
        _, c_h = await _register_and_login(
            client, auth, name="Carl", email="carl@example.com", role="caretaker"
        )
        await _link_member(client, "anna@example.com", p1_h, d_h)
        await _link_member(client, "anna@example.com", p1_h, c_h)

        # Doctor & Caretaker cannot call /search or /search/voice (Table 2.2, FR-M8-07)
        assert (
            await client.post("/api/v1/search", json={"text": "medicine"}, headers=d_h)
        ).status_code == 403
        assert (
            await client.post("/api/v1/search", json={"text": "medicine"}, headers=c_h)
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/search/voice",
                files={"file": ("q.wav", _SAMPLE_WAV, "audio/wav")},
                headers=d_h,
            )
        ).status_code == 403

        # P1 saves a note and Dr. Lee saves a care note; P2 saves a private note
        await client.post(
            "/api/v1/memories/text",
            json={"text": "Spare front door key given to neighbour Sarah."},
            headers=p1_h,
        )
        await client.post(
            "/api/v1/memories/care-note",
            json={
                "patient_id": str(p1_id),
                "text": "Check blood pressure every Tuesday morning before tea.",
            },
            headers=d_h,
        )
        await client.post(
            "/api/v1/memories/text",
            json={"text": "Bob secret passport safe combination."},
            headers=p2_h,
        )

        # Voice query recognition returns editable recognized_text (FR-M4-02, 06)
        speech: FakeSpeechRecognizer = app.state.test_speech
        speech.default_text = "blood pressure Tuesday morning"
        v_res = await client.post(
            "/api/v1/search/voice",
            files={"file": ("q.wav", _SAMPLE_WAV, "audio/wav")},
            data={"duration_s": "3.0"},
            headers=p1_h,
        )
        assert v_res.status_code == 200
        assert v_res.json()["recognized_text"] == "blood pressure Tuesday morning"

        # Semantic search finds Dr. Lee's care note with author metadata (FR-M5-05, 06)
        s_res = await client.post(
            "/api/v1/search",
            json={"text": v_res.json()["recognized_text"]},
            headers=p1_h,
        )
        assert s_res.status_code == 200
        body = s_res.json()
        assert body["kind"] == "results"
        assert len(body["items"]) == 1
        assert body["items"][0]["type"] == "care_note"
        assert body["items"][0]["author_name"] == "Dr. Lee"
        assert "Tuesday morning" in body["items"][0]["matching_passage"]

        # P1 searching for P2's secret content gets empty (strict owner isolation FR-M5-05, 08)
        isolated = (
            await client.post(
                "/api/v1/search", json={"text": "passport safe combination"}, headers=p1_h
            )
        ).json()
        assert isolated["kind"] == "empty"
        assert isolated["message"] == "No matching memories found."

        # Item question when no photo sighting stored -> item_not_found + fallback (FR-M5-12)
        not_stored = (
            await client.post("/api/v1/search", json={"text": "Where are my keys?"}, headers=p1_h)
        ).json()
        assert not_stored["kind"] == "item_not_found"
        assert not_stored["message"] == "No photo of this item has been saved."
        assert len(not_stored["items"]) == 1  # semantic fallback matched "Spare front door key..."

        # Sightings exist -> returns item_answer with latest, earlier & statement (FR-M5-10..13)
        item_lookup: InMemoryItemSightingLookup = app.state.test_item_lookup
        older_photo = uuid4()
        newer_photo = uuid4()
        item_lookup.add(
            p1_id,
            ItemSighting(
                item_id=uuid4(),
                memory_id=older_photo,
                item_name="keys",
                item_key="key",
                place_label="hallway table",
                sighted_at=datetime(2026, 12, 7, 9, 0, tzinfo=UTC),
                origin="detected",
                confidence=0.81,
            ),
        )
        item_lookup.add(
            p1_id,
            ItemSighting(
                item_id=uuid4(),
                memory_id=newer_photo,
                item_name="keys",
                item_key="key",
                place_label="kitchen shelf",
                sighted_at=datetime(2026, 12, 8, 10, 30, tzinfo=UTC),
                origin="detected",
                confidence=0.93,
            ),
        )

        found = (
            await client.post(
                "/api/v1/search", json={"text": "Where did I put my house keys?"}, headers=p1_h
            )
        ).json()
        assert found["kind"] == "item_answer"
        assert found["latest"]["memory_id"] == str(newer_photo)
        assert found["latest"]["place_label"] == "kitchen shelf"
        assert len(found["earlier"]) == 1
        assert found["earlier"][0]["place_label"] == "hallway table"
        assert "The item may have moved." in found["statement"]

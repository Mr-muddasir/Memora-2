"""API tests for M1: registration, verification gate, login, reset, profile, deletion."""

from __future__ import annotations

from uuid import UUID

import httpx
import pytest
from asgi_lifespan import LifespanManager

from app.config import Settings
from app.domain.errors import Messages
from tests.fakes import build_in_memory_app


@pytest.mark.asyncio
async def test_register_verify_login_refresh_logout_flow(test_settings: Settings) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        # Must accept privacy notice (FR-M1-17)
        no_privacy = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Anna Smith",
                "email": "anna@example.com",
                "password": "StrongPassword!99",
                "role": "patient",
                "privacy_notice_accepted": False,
            },
        )
        assert no_privacy.status_code == 422

        # Short or common password rejected (FR-M1-05)
        for bad_pw in ("short", "password123", "12345678"):
            res = await client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Anna Smith",
                    "email": "anna@example.com",
                    "password": bad_pw,
                    "role": "patient",
                    "privacy_notice_accepted": True,
                },
            )
            assert res.status_code == 422

        # Valid registration
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Anna Smith",
                "email": "anna@example.com",
                "password": "StrongPassword!99",
                "role": "patient",
                "privacy_notice_accepted": True,
            },
        )
        assert reg.status_code == 201
        user_id = UUID(reg.json()["user_id"])

        # Duplicate email rejected (FR-M1-04)
        dup = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Anna Two",
                "email": "ANNA@example.com",
                "password": "StrongPassword!99",
                "role": "patient",
                "privacy_notice_accepted": True,
            },
        )
        assert dup.status_code == 409

        # Unverified cannot log in (FR-M1-06)
        unverified = await client.post(
            "/api/v1/auth/login",
            json={"email": "anna@example.com", "password": "StrongPassword!99"},
        )
        assert unverified.status_code == 403
        assert unverified.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"

        # Resend verification and verify
        resend = await client.post(
            "/api/v1/auth/resend-verification", json={"email": "anna@example.com"}
        )
        assert resend.status_code == 200
        token = auth.latest_verification_token(user_id)
        assert token is not None
        await auth.verify_email_token(token)

        # Wrong email and wrong password return identical message (FR-M1-08)
        wrong_pw = await client.post(
            "/api/v1/auth/login",
            json={"email": "anna@example.com", "password": "WrongPassword!99"},
        )
        wrong_email = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "StrongPassword!99"},
        )
        assert wrong_pw.status_code == 401
        assert wrong_email.status_code == 401
        assert wrong_pw.json()["error"]["message"] == wrong_email.json()["error"]["message"]

        # Login succeeds
        logged_in = await client.post(
            "/api/v1/auth/login",
            json={"email": "anna@example.com", "password": "StrongPassword!99"},
        )
        assert logged_in.status_code == 200
        tokens = logged_in.json()["tokens"]
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        # Refresh rotates token; old refresh token is invalidated
        refreshed = await client.post(
            "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        )
        assert refreshed.status_code == 200
        reused = await client.post(
            "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        )
        assert reused.status_code == 401

        # Logout revokes refresh tokens (FR-M1-12)
        new_refresh = refreshed.json()["refresh_token"]
        logout_res = await client.post("/api/v1/auth/logout", headers=headers)
        assert logout_res.status_code == 204
        after_logout = await client.post(
            "/api/v1/auth/refresh", json={"refresh_token": new_refresh}
        )
        assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_password_reset_no_enumeration_and_confirm(test_settings: Settings) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Bob",
                "email": "bob@example.com",
                "password": "OldPassword!99",
                "role": "doctor",
                "privacy_notice_accepted": True,
            },
        )
        uid = UUID(reg.json()["user_id"])
        await auth.verify_email_token(auth.latest_verification_token(uid) or "")

        # Registered and unknown emails get exact same response (FR-M1-13)
        r1 = await client.post("/api/v1/auth/password-reset", json={"email": "bob@example.com"})
        r2 = await client.post("/api/v1/auth/password-reset", json={"email": "ghost@example.com"})
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json()["message"] == Messages.PASSWORD_RESET_SENT
        assert r1.json()["message"] == r2.json()["message"]

        reset_tok = auth.latest_reset_token(uid)
        assert reset_tok is not None

        # Weak new password rejected
        weak = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": reset_tok, "new_password": "password"},
        )
        assert weak.status_code == 422

        # Valid reset succeeds and new password works
        ok = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": reset_tok, "new_password": "BrandNewPassword!77"},
        )
        assert ok.status_code == 200
        login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "BrandNewPassword!77"},
        )
        assert login_res.status_code == 200


@pytest.mark.asyncio
async def test_profile_role_immutable_email_change_consent_and_deletion(
    test_settings: Settings,
) -> None:
    app, auth, _, _ = build_in_memory_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Clara",
                "email": "clara@example.com",
                "password": "ClaraPassword!99",
                "role": "patient",
                "privacy_notice_accepted": True,
            },
        )
        uid = UUID(reg.json()["user_id"])
        await auth.verify_email_token(auth.latest_verification_token(uid) or "")
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "clara@example.com", "password": "ClaraPassword!99"},
        )
        headers = {"Authorization": f"Bearer {login.json()['tokens']['access_token']}"}

        # Attempting to change role is rejected (FR-M1-10)
        bad_role = await client.patch("/api/v1/profile", json={"role": "doctor"}, headers=headers)
        assert bad_role.status_code == 422

        # Name update + email change keeps old email active until verified (FR-M1-15/16)
        upd = await client.patch(
            "/api/v1/profile",
            json={"name": "Clara Jones", "email": "clara.new@example.com"},
            headers=headers,
        )
        assert upd.status_code == 200
        assert upd.json()["profile"]["name"] == "Clara Jones"
        assert upd.json()["profile"]["email"] == "clara@example.com"
        assert upd.json()["email_change_pending"] is True

        await auth.verify_email_change_token(auth.latest_email_change_token(uid) or "")
        prof = await client.get("/api/v1/profile", headers=headers)
        assert prof.json()["email"] == "clara.new@example.com"

        # LLM consent recorded for Patient (FR-M5-21)
        consent = await client.post("/api/v1/profile/llm-consent", headers=headers)
        assert consent.status_code == 200
        assert consent.json()["llm_consent_at"] is not None

        # Delete requires confirm=true (FR-M1-19)
        no_confirm = await client.request(
            "DELETE", "/api/v1/account", json={"confirm": False}, headers=headers
        )
        assert no_confirm.status_code == 422

        deleted = await client.request(
            "DELETE", "/api/v1/account", json={"confirm": True}, headers=headers
        )
        assert deleted.status_code == 202

        # Profile is gone -> subsequent authenticated request returns 401
        after = await client.get("/api/v1/profile", headers=headers)
        assert after.status_code == 401

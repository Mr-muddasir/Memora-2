"""Tests for LocalTokenVerifier and JwksTokenVerifier (FR-BE-02, PRD §13)."""

from __future__ import annotations

import json
import time
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from app.common.security import LOCAL_ISSUER, JwksTokenVerifier, LocalTokenVerifier
from app.domain.errors import UnauthenticatedError

_SECRET = "local-test-secret-that-is-at-least-32-chars"


def _make_local_token(**overrides: object) -> str:
    now = int(time.time())
    payload: dict[str, object] = {
        "sub": str(uuid4()),
        "aud": "authenticated",
        "iss": LOCAL_ISSUER,
        "iat": now,
        "exp": now + 300,
        "session_id": "sess-1",
    }
    payload.update(overrides)
    return jwt.encode(payload, _SECRET, algorithm="HS256")


@pytest.mark.asyncio
async def test_local_verifier_accepts_valid_token() -> None:
    verifier = LocalTokenVerifier(_SECRET, "authenticated")
    uid = uuid4()
    token = _make_local_token(sub=str(uid))
    claims = await verifier.verify(token)
    assert claims.user_id == uid
    assert claims.session_id == "sess-1"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": int(time.time()) - 120},
        {"aud": "wrong"},
        {"iss": "wrong"},
        {"sub": "not-a-uuid"},
    ],
)
async def test_local_verifier_rejects_invalid_claims(overrides: dict[str, object]) -> None:
    verifier = LocalTokenVerifier(_SECRET, "authenticated")
    token = _make_local_token(**overrides)
    with pytest.raises(UnauthenticatedError):
        await verifier.verify(token)


@pytest.mark.asyncio
async def test_local_verifier_rejects_wrong_secret() -> None:
    verifier = LocalTokenVerifier("other-secret-that-is-at-least-32-chars", "authenticated")
    with pytest.raises(UnauthenticatedError):
        await verifier.verify(_make_local_token())


@pytest.mark.asyncio
async def test_jwks_verifier_verifies_caches_and_throttles_unknown_kid() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk_dict["kid"] = "key-1"

    fetches = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal fetches
        fetches += 1
        return httpx.Response(200, json={"keys": [jwk_dict]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        verifier = JwksTokenVerifier(
            jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
            issuer="https://example.supabase.co/auth/v1",
            audience="authenticated",
            http=client,
            min_refresh_interval_s=60,
        )
        now = int(time.time())
        uid = uuid4()
        token = jwt.encode(
            {
                "sub": str(uid),
                "aud": "authenticated",
                "iss": "https://example.supabase.co/auth/v1",
                "role": "authenticated",
                "iat": now,
                "exp": now + 300,
            },
            private_key,
            algorithm="RS256",
            headers={"kid": "key-1"},
        )
        claims1 = await verifier.verify(token)
        claims2 = await verifier.verify(token)
        assert claims1.user_id == uid
        assert claims2.user_id == uid
        assert fetches == 1  # cached

        # Forged unknown kid must not trigger another fetch within min_refresh_interval_s
        bad_kid_token = jwt.encode(
            {"sub": str(uid), "aud": "authenticated", "iss": "x", "iat": now, "exp": now + 300},
            private_key,
            algorithm="RS256",
            headers={"kid": "unknown-kid"},
        )
        with pytest.raises(UnauthenticatedError):
            await verifier.verify(bad_kid_token)
        assert fetches == 1

        # Token with non-authenticated role is rejected
        anon_token = jwt.encode(
            {
                "sub": str(uid),
                "aud": "authenticated",
                "iss": "https://example.supabase.co/auth/v1",
                "role": "anon",
                "iat": now,
                "exp": now + 300,
            },
            private_key,
            algorithm="RS256",
            headers={"kid": "key-1"},
        )
        with pytest.raises(UnauthenticatedError):
            await verifier.verify(anon_token)

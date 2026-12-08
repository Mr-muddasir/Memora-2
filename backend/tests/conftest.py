"""Shared pytest fixtures for backend tests."""

from __future__ import annotations

import pytest

from app.config import AppEnv, AuthProviderName, Settings


@pytest.fixture
def test_settings() -> Settings:
    """Safe, self-contained Settings for unit tests (no .env file required)."""
    return Settings(
        _env_file=None,
        app_env=AppEnv.TEST,
        log_level="INFO",
        log_hash_salt="test-salt-that-is-at-least-32-characters-long",
        auth_provider=AuthProviderName.LOCAL,
        local_jwt_secret="test-jwt-secret-that-is-at-least-32-characters",
        database_url="postgresql+asyncpg://memora:memora@localhost:5432/memora",
        mongodb_uri="mongodb://localhost:27017",
        redis_url="redis://localhost:6379/0",
    )

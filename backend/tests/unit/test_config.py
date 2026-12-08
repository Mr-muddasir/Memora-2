"""Tests for fail-fast configuration validation (PRD §9.6, NFR-MAINT-04)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import (
    AppEnv,
    AuthProviderName,
    DetectAdapterName,
    EmbedAdapterName,
    LlmAdapterName,
    PushAdapterName,
    Settings,
    SpeechAdapterName,
    StorageAdapterName,
)


def _base_kwargs() -> dict[str, object]:
    return {
        "_env_file": None,
        "app_env": AppEnv.LOCAL,
        "log_hash_salt": "a" * 32,
        "auth_provider": AuthProviderName.LOCAL,
        "local_jwt_secret": "b" * 32,
        "database_url": "postgresql+asyncpg://memora:memora@localhost:5432/memora",
        "mongodb_uri": "mongodb://localhost:27017",
        "redis_url": "redis://localhost:6379/0",
    }


def test_short_secrets_rejected() -> None:
    kwargs = _base_kwargs()
    kwargs["log_hash_salt"] = "short"
    with pytest.raises(ValidationError, match="LOG_HASH_SALT"):
        Settings(**kwargs)  # type: ignore[arg-type]

    kwargs = _base_kwargs()
    kwargs["local_jwt_secret"] = "short"
    with pytest.raises(ValidationError, match="LOCAL_JWT_SECRET"):
        Settings(**kwargs)  # type: ignore[arg-type]


def test_supabase_auth_requires_all_supabase_keys() -> None:
    kwargs = _base_kwargs()
    kwargs["auth_provider"] = AuthProviderName.SUPABASE
    kwargs.pop("local_jwt_secret")
    with pytest.raises(ValidationError, match="SUPABASE_URL"):
        Settings(**kwargs)  # type: ignore[arg-type]


def test_production_rejects_local_or_fake_adapters() -> None:
    kwargs = _base_kwargs()
    kwargs["app_env"] = AppEnv.PRODUCTION
    with pytest.raises(ValidationError, match="Unsafe production settings"):
        Settings(**kwargs)  # type: ignore[arg-type]


def test_production_accepts_real_adapters() -> None:
    kwargs = _base_kwargs()
    kwargs.update(
        {
            "app_env": AppEnv.PRODUCTION,
            "auth_provider": AuthProviderName.SUPABASE,
            "supabase_url": "https://proj.supabase.co",
            "supabase_jwks_url": "https://proj.supabase.co/auth/v1/.well-known/jwks.json",
            "supabase_service_key": "c" * 40,
            "storage_adapter": StorageAdapterName.SUPABASE,
            "push_adapter": PushAdapterName.FCM,
            "speech_adapter": SpeechAdapterName.WHISPER,
            "embed_adapter": EmbedAdapterName.MINILM,
            "detect_adapter": DetectAdapterName.OWL,
            "llm_adapter": LlmAdapterName.GEMINI,
        }
    )
    cfg = Settings(**kwargs)  # type: ignore[arg-type]
    assert cfg.is_production is True


def test_passage_overlap_must_be_smaller_than_words() -> None:
    kwargs = _base_kwargs()
    kwargs["passage_words"] = 50
    kwargs["passage_overlap"] = 50
    with pytest.raises(ValidationError, match="PASSAGE_OVERLAP"):
        Settings(**kwargs)  # type: ignore[arg-type]


def test_csv_fields_split_cleanly() -> None:
    kwargs = _base_kwargs()
    kwargs["cors_origins"] = " https://a.example , https://b.example , "
    kwargs["detect_vocab"] = "keys, glasses, wallet"
    cfg = Settings(**kwargs)  # type: ignore[arg-type]
    assert cfg.cors_origins == ["https://a.example", "https://b.example"]
    assert cfg.detect_vocab == ["keys", "glasses", "wallet"]

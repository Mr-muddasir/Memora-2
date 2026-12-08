"""Typed application settings read from environment variables (PRD §9.6).

All tunable values live here so they can change without code changes.
The app fails fast at startup when a required value is missing or unsafe.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from typing import Annotated, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_MIN_SECRET_LENGTH = 32


class AppEnv(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class AuthProviderName(StrEnum):
    SUPABASE = "supabase"
    LOCAL = "local"


class StorageAdapterName(StrEnum):
    SUPABASE = "supabase"
    LOCAL = "local"


class PushAdapterName(StrEnum):
    FCM = "fcm"
    FAKE = "fake"


class SpeechAdapterName(StrEnum):
    WHISPER = "whisper"
    FAKE = "fake"


class EmbedAdapterName(StrEnum):
    MINILM = "minilm"
    FAKE = "fake"


class DetectAdapterName(StrEnum):
    OWL = "owl"
    FAKE = "fake"


class LlmAdapterName(StrEnum):
    GEMINI = "gemini"
    FAKE = "fake"


def _split_csv(value: object) -> object:
    """Turn a comma-separated env string into a clean list."""
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return value


class Settings(BaseSettings):
    """Every configuration value of the backend. See `.env.example`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- App ---
    app_env: AppEnv = AppEnv.LOCAL
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR)$")
    log_hash_salt: SecretStr
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)
    max_request_mb: int = Field(default=12, ge=1, le=100)

    # --- Auth ---
    auth_provider: AuthProviderName
    jwt_audience: str = "authenticated"
    access_token_ttl_s: int = Field(default=3600, ge=60)
    refresh_token_ttl_s: int = Field(default=2_592_000, ge=3600)
    min_password_length: int = Field(default=8, ge=8, le=128)
    local_jwt_secret: SecretStr | None = None
    supabase_url: str | None = None
    supabase_jwks_url: str | None = None
    supabase_service_key: SecretStr | None = None

    # --- Postgres ---
    database_url: SecretStr
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)

    # --- File storage ---
    storage_adapter: StorageAdapterName = StorageAdapterName.LOCAL
    storage_bucket_photos: str = "memora-photos"
    storage_bucket_audio: str = "memora-audio"
    local_storage_dir: str = "./var/storage"
    signed_url_ttl_s: int = Field(default=900, ge=30, le=900)

    # --- MongoDB ---
    mongodb_uri: SecretStr
    mongodb_db: str = "memora"

    # --- Redis ---
    redis_url: SecretStr

    # --- Push ---
    push_adapter: PushAdapterName = PushAdapterName.FAKE
    fcm_credentials_json: str | None = None

    # --- AI components ---
    speech_adapter: SpeechAdapterName = SpeechAdapterName.FAKE
    speech_model: str = "small.en"
    speech_compute: str = "int8"
    embed_adapter: EmbedAdapterName = EmbedAdapterName.FAKE
    embed_model: str = "all-MiniLM-L6-v2"
    detect_adapter: DetectAdapterName = DetectAdapterName.FAKE
    detect_vocab: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "keys",
            "glasses",
            "wallet",
            "phone",
            "remote control",
            "medicine bottle",
            "cup",
            "bag",
            "book",
            "umbrella",
            "watch",
        ]
    )
    detect_min_conf: float = Field(default=0.25, gt=0, lt=1)
    detect_max_items: int = Field(default=15, ge=1, le=100)
    detect_max_edge_px: int = Field(default=1024, ge=256, le=4096)
    llm_adapter: LlmAdapterName = LlmAdapterName.FAKE
    llm_model: str = "gemini-2.5-flash"
    llm_api_key: SecretStr | None = None
    llm_timeout_s: float = Field(default=30, gt=0, le=120)
    llm_max_output_tokens: int = Field(default=512, ge=64, le=4096)
    ai_circuit_failures: int = Field(default=5, ge=1)
    ai_circuit_reset_s: int = Field(default=60, ge=1)

    # --- Limits (PRD §2) ---
    max_voice_seconds: int = Field(default=300, ge=1)
    max_voice_query_seconds: int = Field(default=30, ge=1)
    max_photo_mb: int = Field(default=10, ge=1)
    max_transcript_chars: int = Field(default=100_000, ge=1)
    max_transcript_file_mb: int = Field(default=1, ge=1)
    search_top_k: int = Field(default=10, ge=1, le=50)
    min_relevance: float = Field(default=0.35, ge=0, le=1)
    page_size: int = Field(default=20, ge=1, le=100)
    passage_words: int = Field(default=160, ge=20)
    passage_overlap: int = Field(default=20, ge=0)
    max_pending_link_requests: int = Field(default=20, ge=1)

    # --- Rate limits ---
    rate_limit_default: str = "120/minute"
    rate_limit_auth: str = "10/minute"
    rate_limit_search: str = "30/minute"
    rate_limit_ask: str = "10/minute"

    _split_lists = field_validator("cors_origins", "detect_vocab", mode="before")(_split_csv)

    @property
    def is_production(self) -> bool:
        return self.app_env is AppEnv.PRODUCTION

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        """Reject combinations that would be unsafe or cannot work."""
        _require_secret_length("LOG_HASH_SALT", self.log_hash_salt)
        if self.passage_overlap >= self.passage_words:
            raise ValueError("PASSAGE_OVERLAP must be smaller than PASSAGE_WORDS")
        self._check_auth()
        self._check_production_adapters()
        return self

    def _check_auth(self) -> None:
        if self.auth_provider is AuthProviderName.LOCAL:
            _require_secret_length("LOCAL_JWT_SECRET", self.local_jwt_secret)
            return
        missing = [
            name
            for name, value in (
                ("SUPABASE_URL", self.supabase_url),
                ("SUPABASE_JWKS_URL", self.supabase_jwks_url),
                ("SUPABASE_SERVICE_KEY", self.supabase_service_key),
            )
            if not value
        ]
        if missing:
            raise ValueError(f"Missing settings for Supabase auth: {', '.join(missing)}")

    def _check_production_adapters(self) -> None:
        if not self.is_production:
            return
        problems: list[str] = []
        if self.auth_provider is not AuthProviderName.SUPABASE:
            problems.append("AUTH_PROVIDER must be 'supabase'")
        if self.storage_adapter is not StorageAdapterName.SUPABASE:
            problems.append("STORAGE_ADAPTER must be 'supabase'")
        fakes = {
            "PUSH_ADAPTER": self.push_adapter.value,
            "SPEECH_ADAPTER": self.speech_adapter.value,
            "EMBED_ADAPTER": self.embed_adapter.value,
            "DETECT_ADAPTER": self.detect_adapter.value,
            "LLM_ADAPTER": self.llm_adapter.value,
        }
        problems += [f"{key} must not be 'fake'" for key, value in fakes.items() if value == "fake"]
        if problems:
            raise ValueError("Unsafe production settings: " + "; ".join(problems))


def _require_secret_length(name: str, secret: SecretStr | None) -> None:
    if secret is None or len(secret.get_secret_value()) < _MIN_SECRET_LENGTH:
        raise ValueError(f"{name} must be set and at least {_MIN_SECRET_LENGTH} characters")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once per process (cached)."""
    return Settings()

"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
_DOCKER_OLLAMA_HOSTS = frozenset({"ollama", "host.docker.internal"})


def resolve_local_ollama_base_url(value: str | None) -> str:
    """Resolve OLLAMA_BASE_URL.

    Unset or blank uses local dev (http://localhost:11434). An explicit URL is
    kept, including a private VPS. Docker Compose service hostnames are still
    mapped to that local default so a host-side backend does not call them.
    """
    raw = (value or "").strip()
    if not raw:
        return DEFAULT_OLLAMA_BASE_URL
    if "://" not in raw:
        raw = f"http://{raw}"
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    if host in _DOCKER_OLLAMA_HOSTS:
        return DEFAULT_OLLAMA_BASE_URL
    scheme = parsed.scheme or "http"
    netloc = parsed.netloc
    path = (parsed.path or "").rstrip("/")
    if not netloc:
        return DEFAULT_OLLAMA_BASE_URL
    return f"{scheme}://{netloc}{path}" if path else f"{scheme}://{netloc}"


class Settings(BaseSettings):
    """Central configuration for the Assorti backend."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Assorti"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False

    database_url: str = "sqlite:///./database/assorti.db"
    database_pool_size: int = 5
    database_max_overflow: int = 10
    database_pool_recycle_seconds: int = 1800
    database_pool_timeout_seconds: int = 30
    database_connect_retry_attempts: int = 6
    database_connect_retry_delay_seconds: float = 4.0

    api_v1_prefix: str = "/api/v1"
    # Origin of the web app, used when an owner generates an invite link.
    public_web_url: str = "http://localhost:5173"
    invite_ttl_days: int = 14

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    log_level: str = "INFO"

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        ]
    )
    cors_allow_credentials: bool = True
    cors_allow_methods: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["*"]
    )
    cors_allow_headers: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["*"]
    )

    secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    image_token_expire_minutes: int = 15

    ollama_base_url: str = DEFAULT_OLLAMA_BASE_URL
    ollama_host: str | None = None
    ollama_model: str = "llama3.2"
    ollama_vision_model: str = "qwen3-vl:2b-instruct"
    ollama_embedding_model: str = "nomic-embed-text"
    ollama_timeout_seconds: int = 360
    ollama_lock_wait_timeout_seconds: float = Field(default=30.0, gt=0, le=300, allow_inf_nan=False)
    ollama_num_ctx: int = 8192
    ollama_keep_alive: str = "10m"
    ollama_vision_keep_alive: str = "5m"
    # The garment-vision prompt + base64 image already consume ~2000 tokens; leave enough
    # headroom in both the context window and the output budget for the full metadata JSON.
    vision_num_ctx: int = 4096
    vision_max_output_tokens: int = 768
    vision_provider: str = "ollama"
    fashion_reasoning_provider: str = "deterministic"
    fashion_reasoning_fallback: str = "deterministic"
    # Behind the scenes, Adele's model makes the final pick among the top engine candidates.
    # Falls back to the deterministic winner on timeout or any error.
    fashion_reasoning_llm_final_pass: bool = True
    fashion_reasoning_top_k: int = 4
    remote_vision_url: str = ""
    remote_fashion_url: str = ""
    remote_ai_api_key: str = ""
    allow_public_uploads: bool = False
    # Open self-service signup. Off for beta: accounts are created only through invite links.
    open_registration: bool = False
    # When set, only this email may mint invites. Otherwise the earliest account is the owner.
    owner_email: str = ""
    # Immediate peers allowed to supply X-Forwarded-For. Matches the Nginx container address.
    forwarded_allow_ips: str = "172.28.0.10"
    # Per-IP limits on login and chat. Tests disable this; it is on for every real deployment.
    rate_limit_enabled: bool = True
    allow_model_training_export: bool = False
    # On-machine rembg cut-out stored as the wardrobe image. The original photo is kept.
    remove_background: bool = True
    remove_background_model: str = "u2netp"

    adelle_temperature: float = 0.35
    adelle_max_conversation_messages: int = 20
    adelle_max_output_tokens: int = 384
    rag_top_k: int = 5
    rag_top_k_outfit: int = 2
    rag_vector_store_path: str = "./database/rag_vectors.json"

    @model_validator(mode="after")
    def normalize_ollama_endpoint(self) -> Settings:
        """Prefer OLLAMA_BASE_URL, then OLLAMA_HOST, and rewrite Docker hostnames."""
        if os.environ.get("OLLAMA_BASE_URL"):
            raw = self.ollama_base_url
        elif os.environ.get("OLLAMA_HOST") or self.ollama_host:
            raw = self.ollama_host or self.ollama_base_url
        else:
            raw = self.ollama_base_url
        self.ollama_base_url = resolve_local_ollama_base_url(raw)
        if self.environment.lower() == "production":
            if len(self.secret_key) < 32 or self.secret_key.lower().startswith("replace-"):
                raise ValueError("SECRET_KEY must be configured with at least 32 characters in production")
        elif not self.secret_key:
            self.secret_key = secrets.token_urlsafe(32)
        return self

    @field_validator(
        "cors_origins",
        "cors_allow_methods",
        "cors_allow_headers",
        mode="before",
    )
    @classmethod
    def parse_comma_separated_list(cls, value: str | list[str]) -> list[str]:
        """Allow comma-separated environment variable values."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_development(self) -> bool:
        """Return True when running in development mode."""
        return self.environment.lower() == "development"

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database URL targets SQLite."""
        from app.database.dialects import is_sqlite_url

        return is_sqlite_url(self.database_url)

    @property
    def is_postgresql(self) -> bool:
        """Return True when the configured database URL targets PostgreSQL."""
        from app.database.dialects import is_postgresql_url

        return is_postgresql_url(self.database_url)

    @property
    def is_sql_server(self) -> bool:
        """Return True when the configured database URL targets SQL Server."""
        from app.database.dialects import is_sql_server_url

        return is_sql_server_url(self.database_url)

    @property
    def database_dialect(self) -> str:
        """Return a short label for the configured database dialect."""
        from app.database.dialects import dialect_name_from_url

        return dialect_name_from_url(self.database_url)


settings = Settings()

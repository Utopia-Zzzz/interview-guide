"""Application configuration via pydantic-settings.

Mirrors the Java application.yml configuration structure.
API keys, database passwords, and other secrets should be set via
environment variables or a `.env` file — never committed to Git.
"""

from __future__ import annotations

from functools import cached_property

import redis.asyncio as aioredis
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration, loaded from environment / .env file."""

    # ── Logging ─────────────────────────────────────────────
    log_level: str = "INFO"

    # ── Server ──────────────────────────────────────────────
    server_port: int = 8080
    server_host: str = "0.0.0.0"

    # ── Database ────────────────────────────────────────────
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "interview_guide"
    db_user: str = "postgres"
    db_password: str = "123456"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def database_url_sync(self) -> str:
        """Synchronous URL for PGVector / Alembic."""
        return (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    # ── Redis ───────────────────────────────────────────────
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str = ""

    _redis: aioredis.Redis | None = None

    @cached_property
    def redis(self) -> aioredis.Redis:
        """Lazy-init Redis connection. Access via settings.redis."""
        if self._redis is None:
            self._redis = aioredis.from_url(
                f"redis://{self.redis_host}:{self.redis_port}",
                password=self.redis_password or None,
                decode_responses=True,
            )
        return self._redis

    async def initialize(self) -> None:
        """Warm up connections at startup."""
        _ = self.redis  # trigger Redis connection

    async def close(self) -> None:
        """Close connections at shutdown."""
        if self._redis is not None:
            await self._redis.aclose()

    # ── S3 / File Storage ───────────────────────────────────
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "rustfsadmin"
    s3_secret_key: str = "rustfsadmin"
    s3_bucket: str = "interview-guide"
    s3_region: str = "us-east-1"

    # ── AI Providers ────────────────────────────────────────
    ai_default_provider: str = "dashscope"
    ai_request_timeout: int = 300  # LLM 请求超时（秒），需 <= nginx proxy_read_timeout
    ai_providers: dict = {}

    dashscope_api_key: str = ""
    openai_api_key: str = ""

    # ── Voice ───────────────────────────────────────────────
    voice_asr_model: str = "qwen3-asr-flash-realtime"
    voice_tts_model: str = "qwen3-tts-flash-realtime"
    voice_tts_voice: str = "Cherry"

    # ── File Upload ─────────────────────────────────────────
    max_file_size_mb: int = 10

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()

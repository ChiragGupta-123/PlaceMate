# filepath: backend/app/core/config.py
"""
PlaceMate — Application Settings
==================================

Uses pydantic-settings to load configuration from environment variables
and ``.env`` files.  ``get_settings()`` returns a cached singleton.

SECURITY
────────
• ``judge0_rapidapi_key`` is held as ``SecretStr``.  Its value is
  accessed only inside ``Judge0Sandbox`` at HTTP-send time.
• A validator fails fast if ``sandbox_provider == "judge0"`` and the
  key is missing, with a clear, secret-free message.
• ``llm_api_key`` is held as ``SecretStr`` too, and is only required
  once a non-fake LLM provider is configured (Step 4.4).
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All PlaceMate configuration, loaded from env / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Sandbox provider ────────────────────────────────────────────
    sandbox_provider: str = "fake"  # "fake" or "judge0"

    # ── Judge0 / RapidAPI ───────────────────────────────────────────
    judge0_base_url: str = "https://judge0-ce.p.rapidapi.com"
    judge0_rapidapi_host: str = "judge0-ce.p.rapidapi.com"
    judge0_rapidapi_key: SecretStr | None = None
    judge0_python_language_id: int = 71  # Python 3.8.1 on Judge0 CE

    # ── LLM provider (Phase 4) ──────────────────────────────────────
    llm_provider: str = "fake"  # "fake" today; real adapters land in 4.4
    llm_model: str = "fake-model"
    llm_connect_timeout_s: float = 5.0
    llm_read_timeout_s: float = 30.0
    llm_max_output_tokens: int = 1024
    llm_api_key: SecretStr | None = None

    # ── Interviewer question source (Phase 4) ───────────────────────
    # "mock" keeps the deterministic Phase-1 bank (default, no key needed).
    # "llm" builds the provider at startup and fails fast if it is invalid.
    question_source: str = "mock"

    # ── RAG knowledge retrieval (Phase 5) ───────────────────────────
    rag_enabled: bool = False
    rag_top_k: int = 3
    rag_knowledge_dir: str = "data/knowledge"
    rag_db_path: str = "data/rag_index.sqlite"

    # ── FastAPI & Database (Phase 8) ────────────────────────────────
    database_url: str = "sqlite:///data/placemate.db"
    checkpointer_backend: str = "sqlite"
    cors_origins: list[str] = ["http://localhost:3000"]

    # ── Observability & Security (Phase 11) ─────────────────────────
    log_level: str = "INFO"
    log_json: bool = True
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 60
    max_answer_chars: int = 10_000

    # ── HTTP timeouts ───────────────────────────────────────────────
    connect_timeout_s: float = 5.0
    read_timeout_s: float = 15.0

    # ── Polling ─────────────────────────────────────────────────────
    poll_interval_initial_s: float = 1.0
    poll_interval_max_s: float = 3.0
    poll_backoff: float = 1.5
    poll_max_attempts: int = 12
    poll_deadline_s: float = 25.0

    # ── Retries and mode ────────────────────────────────────────────
    create_max_retries: int = 2
    judge0_use_wait: bool = False

    # ── Execution limits ────────────────────────────────────────────
    max_cpu_time_s: float = 10.0   # Judge0 CE hard cap
    max_wall_time_s: float = 15.0  # Judge0 CE hard cap (B3 fix — was 30.0)
    default_memory_kb: int = 256_000
    max_source_bytes: int = 20_000

    @model_validator(mode="after")
    def _check_judge0_key(self) -> Settings:
        if self.sandbox_provider == "judge0" and not self.judge0_rapidapi_key:
            raise ValueError(
                "JUDGE0_RAPIDAPI_KEY must be set when SANDBOX_PROVIDER=judge0. "
                "Get a free key at https://rapidapi.com/judge0-official/api/judge0-ce"
            )
        return self

    @model_validator(mode="after")
    def _check_llm_key(self) -> Settings:
        if self.llm_provider != "fake" and not self.llm_api_key:
            raise ValueError(
                "LLM_API_KEY must be set when LLM_PROVIDER is not 'fake'."
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached application settings singleton."""
    return Settings()

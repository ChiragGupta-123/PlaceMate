# filepath: backend/tests/unit/test_logging.py
"""Unit tests for structured logging, secret redaction, and request correlation."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Iterator

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.deps import get_db
from app.core.config import Settings
from app.core.database import create_db_engine, create_session_factory, init_db
from app.core.logging import (
    REDACTED,
    SecretRedactingFilter,
    StructuredJsonFormatter,
    clear_request_context,
    configure_logging,
    get_request_id,
    get_session_id,
    reset_request_context,
    set_request_context,
)
from app.main import create_app

SENTINEL_LLM_KEY = "sk-sentinel-unit-test-secret-12345"
SENTINEL_GEMINI_KEY = "AIzaSyFakeUnitTestSentinelKey987654"
SENTINEL_RAPID_KEY = "rapidapi-sentinel-unit-secret-67890"


def test_structured_json_formatter_includes_context_and_fields() -> None:
    clear_request_context()
    tokens = set_request_context(request_id="req-abc-123", session_id="sess-xyz-9")
    try:
        formatter = StructuredJsonFormatter()
        record = logging.LogRecord(
            name="app.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="hello %s",
            args=("world",),
            exc_info=None,
        )
        record.event = "unit_event"
        record.latency_ms = 12.5

        payload = json.loads(formatter.format(record))
        assert payload["level"] == "INFO"
        assert payload["logger"] == "app.test"
        assert payload["message"] == "hello world"
        assert payload["request_id"] == "req-abc-123"
        assert payload["session_id"] == "sess-xyz-9"
        assert payload["event"] == "unit_event"
        assert payload["latency_ms"] == 12.5
        assert "timestamp" in payload
    finally:
        reset_request_context(tokens)

    assert get_request_id() is None
    assert get_session_id() is None


def test_secret_redacting_filter_scrubs_secrets_and_tokens() -> None:
    filt = SecretRedactingFilter(secrets=[SENTINEL_RAPID_KEY])
    assert SENTINEL_RAPID_KEY not in repr(filt)

    record = logging.LogRecord(
        name="app.security",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="keys: %s and token=%s",
        args=(
            f"{SENTINEL_LLM_KEY} {SENTINEL_GEMINI_KEY}",
            f"Bearer supersecret.jwt.token {SENTINEL_RAPID_KEY}",
        ),
        exc_info=None,
    )
    assert filt.filter(record) is True

    formatted = record.getMessage()
    assert SENTINEL_LLM_KEY not in formatted
    assert SENTINEL_GEMINI_KEY not in formatted
    assert SENTINEL_RAPID_KEY not in formatted
    assert "supersecret.jwt.token" not in formatted
    assert REDACTED in formatted


def test_configure_logging_is_idempotent_and_wires_settings_secrets() -> None:
    settings = Settings(
        _env_file=None,
        llm_provider="gemini",
        llm_model="gemini-2.5-flash",
        llm_api_key=SecretStr(SENTINEL_GEMINI_KEY),
        judge0_rapidapi_key=SecretStr(SENTINEL_RAPID_KEY),
        log_level="DEBUG",
        log_json=True,
    )

    logger = configure_logging(level=settings.log_level, json_logs=True, settings=settings)
    first_count = sum(1 for h in logger.handlers if getattr(h, "_placemate_managed", False))
    assert first_count == 1

    configure_logging(level=settings.log_level, json_logs=True, settings=settings)
    second_count = sum(1 for h in logger.handlers if getattr(h, "_placemate_managed", False))
    assert second_count == 1


def test_request_id_middleware_propagates_and_sanitizes_header(
    caplog,
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "logging_test.sqlite3"
    engine = create_db_engine(f"sqlite:///{db_path}")
    init_db(engine)
    session_factory = create_session_factory(engine)
    observed_session_ids: list[str | None] = []

    def _override_db() -> Iterator[object]:
        observed_session_ids.append(get_session_id())
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app = create_app(Settings(_env_file=None, log_json=True))
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)

    try:
        with caplog.at_level(logging.INFO, logger="app.http"):
            res_generated = client.get("/api/v1/health")
            assert res_generated.status_code == 200
            req_id = res_generated.headers.get("X-Request-ID")
            assert req_id is not None and len(req_id) >= 8

            res_echo = client.get(
                "/api/v1/health",
                headers={"X-Request-ID": "trace-client_001"},
            )
            assert res_echo.status_code == 200
            assert res_echo.headers.get("X-Request-ID") == "trace-client_001"

            res_unsafe = client.get(
                "/api/v1/health",
                headers={"X-Request-ID": "bad id with spaces;drop"},
            )
            assert res_unsafe.status_code == 200
            assert res_unsafe.headers.get("X-Request-ID") != "bad id with spaces;drop"

            res_missing = client.get("/api/v1/interviews/sess-corr-42")
            assert res_missing.status_code == 404
    finally:
        app.dependency_overrides.clear()
        engine.dispose()

    assert observed_session_ids == ["sess-corr-42"]
    session_records = [
        r for r in caplog.records if getattr(r, "path", None) == "/api/v1/interviews/sess-corr-42"
    ]
    assert session_records
    # Ensure context was cleared after the request finished.
    assert get_request_id() is None
    assert get_session_id() is None

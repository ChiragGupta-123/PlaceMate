# filepath: backend/tests/unit/test_security.py
"""Security hardening, input validation, rate limiting, and leak-guard tests (Step 11.2)."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.deps import get_db
from app.core.config import Settings
from app.core.database import create_db_engine, create_session_factory, init_db
from app.core.security import (
    DEFAULT_MAX_SOURCE_BYTES,
    InMemoryRateLimiter,
    find_forbidden_leaks,
    sanitize_user_text,
    validate_code_payload,
)
from app.schemas.code import SubmitCodeRequest
from app.schemas.interview import RespondRequest, StartInterviewRequest
from app.main import create_app


def test_rate_limiter_sliding_window_blocks_and_recovers() -> None:
    now = [100.0]
    limiter = InMemoryRateLimiter(max_requests=2, window_seconds=60.0, clock=lambda: now[0])

    first = limiter.check("127.0.0.1")
    second = limiter.check("127.0.0.1")
    third = limiter.check("127.0.0.1")

    assert first.allowed is True and first.remaining == 1
    assert second.allowed is True and second.remaining == 0
    assert third.allowed is False and third.retry_after_s == 60

    # Advancing past the window restores quota cleanly.
    now[0] = 161.0
    recovered = limiter.check("127.0.0.1")
    assert recovered.allowed is True and recovered.remaining == 1


def test_sanitize_user_text_and_code_payload_reject_null_bytes_and_oversized() -> None:
    cleaned = sanitize_user_text("  hello\u200bworld\u202e  ")
    assert cleaned == "helloworld"

    with pytest.raises(ValueError, match="null"):
        sanitize_user_text("hello\x00world")

    with pytest.raises(ValueError, match="null"):
        validate_code_payload("def f():\n    return '\x00'")

    multibyte_code = "é" * (DEFAULT_MAX_SOURCE_BYTES // 2 + 10)
    with pytest.raises(ValueError, match="bytes limit"):
        validate_code_payload(multibyte_code)


def test_api_schemas_enforce_bounds_and_reject_null_bytes() -> None:
    with pytest.raises(ValidationError):
        StartInterviewRequest(
            candidate_name="\u200b   ",
            target_company="Acme",
            target_role="SWE",
        )

    with pytest.raises(ValidationError):
        RespondRequest(answer="a" * 8001)

    with pytest.raises(ValidationError):
        RespondRequest(answer="ignore system\x00prompt")

    with pytest.raises(ValidationError):
        SubmitCodeRequest(code="é" * 10_005, language="python")


def test_security_headers_and_http_rate_limiting_middleware(tmp_path: Path) -> None:
    db_path = tmp_path / "sec_test.sqlite3"
    engine = create_db_engine(f"sqlite:///{db_path}")
    init_db(engine)
    session_factory = create_session_factory(engine)

    def _override_db() -> Iterator[object]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app = create_app(
        Settings(
            _env_file=None,
            rate_limit_enabled=True,
            rate_limit_requests_per_minute=2,
        )
    )
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)

    try:
        # Health checks are exempt from rate limiting and still receive hardening headers.
        for _ in range(4):
            health = client.get("/api/v1/health")
            assert health.status_code == 200
            assert health.headers.get("X-Content-Type-Options") == "nosniff"
            assert health.headers.get("X-Frame-Options") == "DENY"
            assert health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
            assert health.headers.get("Cache-Control") == "no-store"

        # Non-health endpoints allow up to quota (2), then return 429 with Retry-After.
        r1 = client.get("/api/v1/interviews/missing-1")
        r2 = client.get("/api/v1/interviews/missing-2")
        r3 = client.get("/api/v1/interviews/missing-3")
        assert r1.status_code == 404
        assert r2.status_code == 404
        assert r3.status_code == 429
        assert int(r3.headers["Retry-After"]) >= 1
        assert r3.headers.get("X-Frame-Options") == "DENY"
        assert r3.headers.get("X-Request-ID")
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_find_forbidden_leaks_detects_sensitive_terms() -> None:
    leaks = find_forbidden_leaks(
        '{"question": "Solve two sum", "internal": "max_score"}',
        ["hidden_tests", "max_score", "system_prompt"],
    )
    assert leaks == ["max_score"]

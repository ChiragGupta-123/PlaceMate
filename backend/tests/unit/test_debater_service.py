# filepath: backend/tests/unit/test_debater_service.py
"""
Step 6.2 tests: DebaterService (offline, FakeLLM only).
"""

from __future__ import annotations

from typing import Any

import pytest

from app.core.config import Settings
from app.core.enums import Difficulty, InterviewMode
from app.services import problem_bank
from app.services.debater_service import (
    MAX_LLM_CALLS_PER_SESSION,
    DebaterRequest,
    DebaterResult,
    DebaterService,
    FallbackChallenge,
)
from app.tools.fake_llm import FakeLLM
from app.tools.llm_client import LLMConfigurationError

VALID_DRAFT: dict[str, Any] = {
    "challenge": "Your nested loop is O(n^2). How can you make it O(n)?",
    "complexity_analysis": "Nested loop over array; hash map avoids O(n^2).",
    "detected_time_complexity": "O(n^2)",
    "detected_space_complexity": "O(1)",
}

FALLBACK = FallbackChallenge(
    challenge="Mock fallback challenge",
    analysis="Mock fallback analysis",
)


def _settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "question_source": "mock",
        "llm_provider": "fake",
        "sandbox_provider": "fake",
    }
    values.update(overrides)
    return Settings(**values)


def _request(**overrides: Any) -> DebaterRequest:
    values: dict[str, Any] = {
        "mode": InterviewMode.STANDARD,
        "difficulty": Difficulty.MEDIUM,
        "execution_status": "passed",
        "fallback": FALLBACK,
        "code_submission": "def two_sum(nums, target):\n    return [0, 1]\n",
        "perf_ok": False,
        "problem_id": "two_sum",
        "company": "Acme",
        "role": "Backend Engineer",
    }
    values.update(overrides)
    return DebaterRequest(**values)


def _service(
    llm: Any,
    *,
    settings: Settings | None = None,
    max_llm_calls: int = MAX_LLM_CALLS_PER_SESSION,
) -> DebaterService:
    return DebaterService(
        llm=llm,
        settings=settings or _settings(),
        problem_bank=problem_bank,
        max_llm_calls=max_llm_calls,
    )


def test_mock_mode_returns_fallback_without_calling_llm() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    svc = DebaterService(llm=fake, settings=_settings(), use_llm=False)

    result = svc.get_challenge(_request())

    assert isinstance(result, DebaterResult)
    assert result.source == "fallback"
    assert result.challenge == FALLBACK.challenge
    assert result.complexity_analysis == FALLBACK.analysis
    assert result.llm_calls_used == 0
    assert len(fake.calls) == 0


def test_valid_llm_response_returns_challenge_and_tracks_call() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    result = _service(fake).get_challenge(_request())

    assert result.source == "llm"
    assert result.challenge == VALID_DRAFT["challenge"]
    assert result.complexity_analysis == VALID_DRAFT["complexity_analysis"]
    assert result.llm_calls_used == 1
    assert len(fake.calls) == 1
    assert fake.calls[0].response_schema is not None


@pytest.mark.parametrize(
    "first",
    [
        "{not json",
        {"challenge": "x"},  # missing complexity_analysis
        {**VALID_DRAFT, "optimization_probe_done": False},  # extra forbidden
    ],
)
def test_bad_output_retries_once_then_succeeds(first: Any) -> None:
    fake = FakeLLM(responses=[first, VALID_DRAFT])
    result = _service(fake).get_challenge(_request())

    assert result.source == "llm"
    assert result.llm_calls_used == 2
    assert len(fake.calls) == 2


@pytest.mark.parametrize("scenario", ["timeout", "unavailable", "bad_output"])
def test_transient_errors_retry_once_then_fallback(scenario: str) -> None:
    fake = FakeLLM(scenarios=[scenario, scenario])
    result = _service(fake).get_challenge(_request())

    assert result.source == "fallback"
    assert result.llm_calls_used == 2
    assert len(fake.calls) == 2


@pytest.mark.parametrize("scenario", ["quota", "auth"])
def test_non_retryable_errors_stop_after_one_call(scenario: str) -> None:
    fake = FakeLLM(scenarios=[scenario, "ok"])
    result = _service(fake).get_challenge(_request())

    assert result.source == "fallback"
    assert result.llm_calls_used == 1
    assert len(fake.calls) == 1


def test_call_cap_prevents_extra_llm_requests() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    result = _service(fake, max_llm_calls=5).get_challenge(
        _request(llm_calls_so_far=5)
    )

    assert result.source == "fallback"
    assert result.llm_calls_used == 0
    assert len(fake.calls) == 0


def test_prompts_never_leak_hidden_tests_perf_tests_or_rubrics() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    _service(fake).get_challenge(_request(problem_id="two_sum"))

    blob = f"{fake.calls[0].system_prompt}\n{fake.calls[0].user_prompt}".lower()
    assert "two sum" in blob
    for forbidden in (
        "hidden_tests",
        "perf_test",
        "perf_budget_ms",
        "rubric",
        "code_correctness",
        "20.0",
    ):
        assert forbidden not in blob


def test_get_debater_service_fails_fast_for_invalid_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import debater_service as debater_service_module

    debater_service_module.reset_debater_service()
    settings = Settings(
        _env_file=None,
        question_source="llm",
        llm_provider="not-a-real-provider",
        llm_api_key="dummy-test-key",
        sandbox_provider="fake",
    )
    monkeypatch.setattr(debater_service_module, "get_settings", lambda: settings)
    try:
        with pytest.raises(LLMConfigurationError):
            debater_service_module.get_debater_service()
    finally:
        debater_service_module.reset_debater_service()

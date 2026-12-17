# filepath: backend/tests/unit/test_assessor_service.py
"""
Step 7.3 tests: AssessorService (offline, FakeLLM only).
"""

from __future__ import annotations

from typing import Any

import pytest

from app.core.config import Settings
from app.core.enums import Difficulty, InterviewMode
from app.rubrics.sde import RUBRIC_CATEGORIES
from app.schemas.report import InterviewScorecard, Verdict
from app.services.assessor_service import (
    MAX_LLM_CALLS_PER_SESSION,
    AssessorRequest,
    AssessorResult,
    AssessorService,
)
from app.services.report_service import build_scorecard
from app.services.scoring_service import (
    evaluate_execution_evidence,
    score_mock_heuristic,
)
from app.tools.fake_llm import FakeLLM
from app.tools.llm_client import LLMConfigurationError

VALID_DRAFT: dict[str, Any] = {
    "category_ratings": {cat: 9.0 for cat in RUBRIC_CATEGORIES},
    "strengths": ["Strong algorithmic reasoning", "Clear communication"],
    "weaknesses": ["Minor edge case hesitation"],
    "summary": "High-signal engineering performance.",
}


def _fallback(
    execution_history: list[dict[str, Any]] | None = None,
    code_submission: str = "def f(): return 1",
) -> InterviewScorecard:
    history = execution_history or [{"status": "passed"}]
    evidence = evaluate_execution_evidence(history, code_submission)
    scoring = score_mock_heuristic(evidence=evidence, total_turns=5)
    return build_scorecard(
        company="Acme",
        role="Backend",
        scoring=scoring,
        strengths=["Mock fallback strength"],
        weaknesses=["Mock fallback weakness"],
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


def _request(**overrides: Any) -> AssessorRequest:
    history = overrides.get("execution_history", [{"status": "passed", "passed_count": 2, "total_count": 2}])
    code = overrides.get("code_submission", "def two_sum(nums, target): return [0, 1]")
    values: dict[str, Any] = {
        "company": "Acme",
        "role": "Backend",
        "mode": InterviewMode.STANDARD,
        "difficulty": Difficulty.MEDIUM,
        "total_turns": 5,
        "fallback": _fallback(history, code),
        "code_submission": code,
        "execution_history": history,
    }
    values.update(overrides)
    return AssessorRequest(**values)


def _service(
    llm: Any,
    *,
    settings: Settings | None = None,
    max_llm_calls: int = MAX_LLM_CALLS_PER_SESSION,
) -> AssessorService:
    return AssessorService(
        llm=llm,
        settings=settings or _settings(),
        max_llm_calls=max_llm_calls,
    )


def test_mock_mode_returns_fallback_without_calling_llm() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    svc = AssessorService(llm=fake, settings=_settings(), use_llm=False)

    result = svc.assess(_request())

    assert isinstance(result, AssessorResult)
    assert result.source == "fallback"
    assert result.llm_calls_used == 0
    assert result.scorecard == _request().fallback
    assert len(fake.calls) == 0


def test_valid_llm_response_computes_weighted_scorecard() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    result = _service(fake).assess(_request())

    assert result.source == "llm"
    assert result.llm_calls_used == 1
    assert result.scorecard.total_score == pytest.approx(90.0)
    assert result.scorecard.verdict == Verdict.strong_hire
    assert result.scorecard.strengths == VALID_DRAFT["strengths"]
    assert fake.calls[0].response_schema is not None


def test_d2_code_not_scored_rescales_llm_ratings_and_ignores_infra_errors() -> None:
    ratings = {cat: 8.0 for cat in RUBRIC_CATEGORIES}
    ratings["code_correctness"] = 10.0  # even if LLM sets non-zero, D2 forces 0 + rescale
    fake = FakeLLM(responses=[{**VALID_DRAFT, "category_ratings": ratings}])

    result = _service(fake).assess(
        _request(
            execution_history=[
                {"status": "infra_error", "error": "Judge0 down"},
                {"status": "not_evaluated", "error": "Judge0 down"},
            ]
        )
    )

    assert result.source == "llm"
    assert result.scorecard.code_not_scored is True
    assert result.scorecard.rubric_scores["code_correctness"] == 0.0
    assert result.scorecard.total_score == pytest.approx(80.0)
    assert "not scored (technical problem)" in result.scorecard.final_feedback
    assert "Judge0 down" not in fake.calls[0].user_prompt


@pytest.mark.parametrize(
    "first",
    [
        "{not json",
        {"strengths": ["ok"]},
        {**VALID_DRAFT, "total_score": 100.0},
    ],
)
def test_bad_output_retries_once_then_succeeds(first: Any) -> None:
    fake = FakeLLM(responses=[first, VALID_DRAFT])
    result = _service(fake).assess(_request())

    assert result.source == "llm"
    assert result.llm_calls_used == 2
    assert len(fake.calls) == 2


@pytest.mark.parametrize("scenario", ["timeout", "unavailable", "bad_output"])
def test_transient_errors_retry_once_then_fallback(scenario: str) -> None:
    fake = FakeLLM(scenarios=[scenario, scenario])
    result = _service(fake).assess(_request())

    assert result.source == "fallback"
    assert result.llm_calls_used == 2


@pytest.mark.parametrize("scenario", ["quota", "auth"])
def test_non_retryable_errors_stop_after_one_call(scenario: str) -> None:
    fake = FakeLLM(scenarios=[scenario, "ok"])
    result = _service(fake).assess(_request())

    assert result.source == "fallback"
    assert result.llm_calls_used == 1
    assert len(fake.calls) == 1


def test_call_cap_prevents_extra_llm_requests() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    result = _service(fake, max_llm_calls=5).assess(_request(llm_calls_so_far=5))

    assert result.source == "fallback"
    assert result.llm_calls_used == 0
    assert len(fake.calls) == 0


def test_prompts_never_leak_rubric_weights_or_hidden_tests() -> None:
    fake = FakeLLM(responses=[VALID_DRAFT])
    _service(fake).assess(_request())

    blob = f"{fake.calls[0].system_prompt}\n{fake.calls[0].user_prompt}".lower()
    for forbidden in ("20.0", "15.0", "10.0", "5.0", "rubric_weight", "hidden_test", "perf_test"):
        assert forbidden not in blob


def test_get_assessor_service_fails_fast_for_invalid_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import assessor_service as assessor_service_module

    assessor_service_module.reset_assessor_service()
    settings = Settings(
        _env_file=None,
        question_source="llm",
        llm_provider="not-a-real-provider",
        llm_api_key="dummy-test-key",
        sandbox_provider="fake",
    )
    monkeypatch.setattr(assessor_service_module, "get_settings", lambda: settings)
    try:
        with pytest.raises(LLMConfigurationError):
            assessor_service_module.get_assessor_service()
    finally:
        assessor_service_module.reset_assessor_service()

# filepath: backend/tests/unit/test_scoring_service.py
"""
Step 7.1 tests: deterministic rubric scoring, D2 rescaling, verdict tiers,
and InterviewScorecard validation.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.rubrics.sde import RUBRIC_CATEGORIES
from app.schemas.report import InterviewScorecard, Verdict
from app.services.report_service import build_scorecard
from app.services.scoring_service import (
    evaluate_execution_evidence,
    score_from_ratings,
    verdict_for_score,
)


def test_rubric_weights_applied_across_full_and_zero_ratings() -> None:
    evidence = evaluate_execution_evidence(
        [{"status": "passed"}], code_submission="def f(): return 1"
    )
    full = {cat: 10.0 for cat in RUBRIC_CATEGORIES}
    outcome = score_from_ratings(full, evidence=evidence)

    assert outcome.total_score == 100.0
    assert outcome.verdict == Verdict.strong_hire
    assert outcome.rubric_scores == dict(RUBRIC_CATEGORIES)

    zero = {cat: 0.0 for cat in RUBRIC_CATEGORIES}
    zero_out = score_from_ratings(zero, evidence=evidence)
    assert zero_out.total_score == 0.0
    assert zero_out.verdict == Verdict.no_hire


@pytest.mark.parametrize("unscored", ["infra_error", "not_evaluated"])
def test_d2_code_not_scored_excludes_and_rescales_total(unscored: str) -> None:
    evidence = evaluate_execution_evidence(
        [{"status": unscored}], code_submission="def f(): return 1"
    )
    assert evidence.code_not_scored is True

    ratings = {cat: 8.0 for cat in RUBRIC_CATEGORIES}
    ratings["code_correctness"] = 0.0
    outcome = score_from_ratings(ratings, evidence=evidence)

    assert outcome.rubric_scores["code_correctness"] == 0.0
    assert outcome.total_score == pytest.approx(80.0)
    assert outcome.verdict == Verdict.strong_hire

    card = build_scorecard(
        company="Acme",
        role="Backend",
        scoring=outcome,
        strengths=["Clear communication"],
        weaknesses=[],
    )
    assert card.code_not_scored is True
    assert "not scored (technical problem)" in card.final_feedback


def test_code_correctness_bounded_when_no_evaluated_run_passed() -> None:
    failed_ev = evaluate_execution_evidence(
        [{"status": "failed"}], code_submission="def f(): return 0"
    )
    ratings = {cat: 10.0 for cat in RUBRIC_CATEGORIES}
    outcome = score_from_ratings(ratings, evidence=failed_ev)

    assert outcome.rubric_scores["code_correctness"] == pytest.approx(
        RUBRIC_CATEGORIES["code_correctness"] * 0.5
    )

    no_code_ev = evaluate_execution_evidence([], code_submission="")
    no_code_out = score_from_ratings(ratings, evidence=no_code_ev)
    assert no_code_out.rubric_scores["code_correctness"] == 0.0


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (80.0, Verdict.strong_hire),
        (79.99, Verdict.hire),
        (60.0, Verdict.hire),
        (59.99, Verdict.lean_no_hire),
        (40.0, Verdict.lean_no_hire),
        (39.99, Verdict.no_hire),
    ],
)
def test_verdict_thresholds(score: float, expected: Verdict) -> None:
    assert verdict_for_score(score) == expected


def test_scorecard_forbids_extra_fields() -> None:
    evidence = evaluate_execution_evidence([{"status": "passed"}], "x=1")
    outcome = score_from_ratings({cat: 7.0 for cat in RUBRIC_CATEGORIES}, evidence=evidence)
    card = build_scorecard(
        company="Acme",
        role="SDE",
        scoring=outcome,
        strengths=["Good"],
        weaknesses=["None"],
    )
    with pytest.raises(ValidationError):
        InterviewScorecard.model_validate({**card.model_dump(), "extra_key": 1})

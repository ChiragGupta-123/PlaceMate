# filepath: backend/app/services/scoring_service.py
"""
PlaceMate — Deterministic Scoring Service (Step 7.1)
====================================================

Applies ``RUBRIC_CATEGORIES`` weights to normalized (0–10) ratings, enforces
Decision D2 (``infra_error`` / ``not_evaluated`` never penalise the candidate),
caps ``code_correctness`` against real execution evidence, and computes the
hiring verdict deterministically.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.rubrics.sde import RUBRIC_CATEGORIES
from app.schemas.report import Verdict

_UNSCORED_STATUSES: frozenset[str] = frozenset({"infra_error", "not_evaluated"})


@dataclass(frozen=True)
class ExecutionEvidence:
    """Summary of evaluated code execution runs (D2-compliant)."""

    evaluated_count: int
    code_not_scored: bool
    has_evaluated_code: bool
    any_pass: bool


@dataclass(frozen=True)
class ScoringOutcome:
    """Weighted rubric scores, rescaled total, and deterministic verdict."""

    rubric_scores: dict[str, float]
    total_score: float
    verdict: Verdict
    code_not_scored: bool


def evaluate_execution_evidence(
    execution_history: Sequence[Mapping[str, Any]],
    code_submission: str = "",
) -> ExecutionEvidence:
    """Inspect ``execution_history`` ignoring infra/not_evaluated runs (D2)."""
    evaluated = [
        item
        for item in execution_history
        if item.get("status") not in _UNSCORED_STATUSES
    ]
    code_not_scored = bool(execution_history) and not evaluated
    has_evaluated_code = bool(code_submission) and bool(evaluated)
    any_pass = any(item.get("status") == "passed" for item in evaluated)
    return ExecutionEvidence(
        evaluated_count=len(evaluated),
        code_not_scored=code_not_scored,
        has_evaluated_code=has_evaluated_code,
        any_pass=any_pass,
    )


def verdict_for_score(total_score: float) -> Verdict:
    """Map a 0–100 score deterministically to a ``Verdict`` tier."""
    if total_score >= 80.0:
        return Verdict.strong_hire
    if total_score >= 60.0:
        return Verdict.hire
    if total_score >= 40.0:
        return Verdict.lean_no_hire
    return Verdict.no_hire


def score_from_ratings(
    ratings_0_to_10: Mapping[str, float],
    *,
    evidence: ExecutionEvidence,
    categories: Mapping[str, float] | None = None,
) -> ScoringOutcome:
    """Apply rubric weights to 0–10 category ratings with D2 & execution bounds."""
    cats = categories if categories is not None else RUBRIC_CATEGORIES
    rubric_scores: dict[str, float] = {}

    for category, max_score in cats.items():
        if category == "code_correctness" and evidence.code_not_scored:
            rubric_scores[category] = 0.0
            continue

        raw_rating = ratings_0_to_10.get(category, 0.0)
        clamped_rating = max(0.0, min(10.0, float(raw_rating)))
        weighted = round((clamped_rating / 10.0) * max_score, 2)

        if category == "code_correctness" and not evidence.any_pass:
            cap = round(max_score * 0.5, 2) if evidence.has_evaluated_code else 0.0
            weighted = min(weighted, cap)

        rubric_scores[category] = weighted

    return _finalize_scores(rubric_scores, evidence=evidence, categories=cats)


def score_mock_heuristic(
    *,
    evidence: ExecutionEvidence,
    total_turns: int,
    categories: Mapping[str, float] | None = None,
) -> ScoringOutcome:
    """Deterministic Phase-1 mock scoring heuristic (for mock/fallback mode)."""
    cats = categories if categories is not None else RUBRIC_CATEGORIES
    rubric_scores: dict[str, float] = {}

    for category, max_score in cats.items():
        if category == "code_correctness":
            if evidence.code_not_scored:
                rubric_scores[category] = 0.0
            elif evidence.any_pass:
                rubric_scores[category] = max_score
            elif evidence.has_evaluated_code:
                rubric_scores[category] = max_score * 0.3
            else:
                rubric_scores[category] = 0.0
        elif category == "problem_solving":
            rubric_scores[category] = min(max_score, max(0, int(total_turns)) * 3.0)
        else:
            rubric_scores[category] = max_score * 0.6 if total_turns > 0 else 0.0

    return _finalize_scores(rubric_scores, evidence=evidence, categories=cats)


def _finalize_scores(
    rubric_scores: dict[str, float],
    *,
    evidence: ExecutionEvidence,
    categories: Mapping[str, float],
) -> ScoringOutcome:
    if evidence.code_not_scored:
        total_weight = sum(categories.values())
        excluded_weight = categories.get("code_correctness", 0.0)
        denom = total_weight - excluded_weight
        total_score = (
            (sum(rubric_scores.values()) / denom) * 100.0 if denom > 0 else 0.0
        )
    else:
        total_score = sum(rubric_scores.values())

    bounded = round(max(0.0, min(100.0, total_score)), 2)
    return ScoringOutcome(
        rubric_scores=rubric_scores,
        total_score=bounded,
        verdict=verdict_for_score(bounded),
        code_not_scored=evidence.code_not_scored,
    )

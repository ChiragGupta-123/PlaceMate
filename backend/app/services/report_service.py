# filepath: backend/app/services/report_service.py
"""
PlaceMate — Scorecard & Report Builder (Step 7.1)
=================================================

Constructs ``InterviewScorecard`` and formats the human-readable assessment
report, preserving Decision D2's ``not scored (technical problem)`` text.
"""

from __future__ import annotations

from typing import Mapping, Sequence

from app.rubrics.sde import RUBRIC_CATEGORIES
from app.schemas.report import CategoryScore, InterviewScorecard
from app.services.scoring_service import ScoringOutcome


def build_scorecard(
    *,
    company: str,
    role: str,
    scoring: ScoringOutcome,
    strengths: Sequence[str],
    weaknesses: Sequence[str],
    summary: str = "",
    categories: Mapping[str, float] | None = None,
) -> InterviewScorecard:
    """Build a validated ``InterviewScorecard`` and formatted feedback string."""
    cats = categories if categories is not None else RUBRIC_CATEGORIES
    clean_company = (company or "Unknown").strip() or "Unknown"
    clean_role = (role or "Software Engineer").strip() or "Software Engineer"
    clean_strengths = [s.strip() for s in strengths if s and s.strip()]
    clean_weaknesses = [w.strip() for w in weaknesses if w and w.strip()]
    clean_summary = summary.strip()

    category_items: list[CategoryScore] = []
    lines: list[str] = [
        f"Interview Assessment for {clean_company} — {clean_role}",
        "=" * 50,
        f"Total Score: {scoring.total_score:.1f} / 100",
        f"Verdict: {scoring.verdict.value.upper().replace('_', ' ')}",
        "",
        "Category Breakdown:",
    ]

    for cat, max_score in cats.items():
        score = scoring.rubric_scores.get(cat, 0.0)
        is_scored = not (scoring.code_not_scored and cat == "code_correctness")
        category_items.append(
            CategoryScore(
                category=cat,
                score=score,
                max_score=max_score,
                scored=is_scored,
            )
        )
        label = cat.replace("_", " ").title()
        if not is_scored:
            lines.append(f"  {label:.<30} not scored (technical problem)")
        else:
            lines.append(f"  {label:.<30} {score:.1f} / {max_score:.1f}")

    if clean_summary:
        lines.append("")
        lines.append(f"Summary: {clean_summary}")

    lines.append("")
    lines.append(
        f"Strengths: {', '.join(clean_strengths) if clean_strengths else 'N/A'}"
    )
    lines.append(
        f"Areas for Improvement: {', '.join(clean_weaknesses) if clean_weaknesses else 'N/A'}"
    )

    feedback = "\n".join(lines) + "\n"
    return InterviewScorecard(
        company=clean_company,
        role=clean_role,
        categories=category_items,
        rubric_scores=dict(scoring.rubric_scores),
        total_score=scoring.total_score,
        verdict=scoring.verdict,
        strengths=clean_strengths,
        weaknesses=clean_weaknesses,
        summary=clean_summary,
        code_not_scored=scoring.code_not_scored,
        final_feedback=feedback,
    )

# filepath: backend/app/schemas/report.py
"""
PlaceMate — Assessment & Scorecard Schemas (Step 7.1)
=====================================================

Typed Pydantic models for the structured hiring scorecard produced by
the Assessor and report builder.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Verdict(str, Enum):
    """Hiring recommendation tiers derived deterministically from total score."""

    strong_hire = "strong_hire"
    hire = "hire"
    lean_no_hire = "lean_no_hire"
    no_hire = "no_hire"


class CategoryScore(BaseModel):
    """Score for a single rubric category."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    category: str = Field(min_length=1, max_length=80)
    score: float = Field(ge=0.0)
    max_score: float = Field(gt=0.0)
    scored: bool = True


class InterviewScorecard(BaseModel):
    """Complete structured hiring scorecard for a finished interview."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    company: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=120)
    categories: list[CategoryScore]
    rubric_scores: dict[str, float]
    total_score: float = Field(ge=0.0, le=100.0)
    verdict: Verdict
    strengths: list[str]
    weaknesses: list[str]
    summary: str = ""
    code_not_scored: bool = False
    final_feedback: str = Field(min_length=1)


class ReportResponse(BaseModel):
    """Public assessment report returned by the REST API.

    Omits ``max_score`` / rubric weights so they never reach the frontend.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str
    company: str
    role: str
    rubric_scores: dict[str, float]
    total_score: float = Field(ge=0.0, le=100.0)
    verdict: str
    strengths: list[str]
    weaknesses: list[str]
    code_not_scored: bool = False
    final_feedback: str
    created_at: datetime | None = None

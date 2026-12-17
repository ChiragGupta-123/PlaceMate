# filepath: backend/app/schemas/code.py
"""
PlaceMate — Code Submission API Schemas (Step 8.2)
==================================================
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.interview import ExecutionPublicSummary


class SubmitCodeRequest(BaseModel):
    """Candidate code submission payload."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=25_000)
    language: str = Field(default="python", min_length=1, max_length=32)
    answer: str = Field(default="", max_length=4000)

    @field_validator("code", "language")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("must not be blank")
        return clean


class SubmitCodeResponse(BaseModel):
    """API response after submitting code for execution and routing."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str
    interview_phase: str
    current_question: str
    current_question_type: str | None = None
    current_problem_id: str | None = None
    execution_result: ExecutionPublicSummary | None = None
    execution_attempts: int = 0
    infra_retries: int = 0
    is_complete: bool = False

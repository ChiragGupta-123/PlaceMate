# filepath: backend/app/schemas/interview.py
"""
PlaceMate — Interview API Schemas (Step 8.2)
============================================

Strict Pydantic v2 request/response schemas for starting, inspecting, and
responding to interviews.  Never exposes hidden tests, rubric weights, or
system prompts.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import Difficulty, InterviewMode


class StartInterviewRequest(BaseModel):
    """Payload to start a new mock interview session."""

    model_config = ConfigDict(extra="forbid")

    candidate_name: str = Field(min_length=1, max_length=120)
    target_company: str = Field(min_length=1, max_length=120)
    target_role: str = Field(min_length=1, max_length=120)
    interview_mode: InterviewMode = InterviewMode.STANDARD
    difficulty: Difficulty = Difficulty.MEDIUM

    @field_validator("candidate_name", "target_company", "target_role")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("must not be blank")
        return clean


class RespondRequest(BaseModel):
    """Candidate prose answer for the current interview turn."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=8000)

    @field_validator("answer")
    @classmethod
    def _non_blank_answer(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("answer must not be blank")
        return clean


class PublicExampleView(BaseModel):
    """One public test example safe to send to the frontend."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    args: list[Any]
    expected: Any


class PublicProblemView(BaseModel):
    """Sanitized coding problem view (never includes hidden or perf tests)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    statement: str
    function_name: str
    difficulty: str
    public_examples: list[PublicExampleView]


class ExecutionPublicSummary(BaseModel):
    """Sanitized execution outcome summary safe for API clients."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: str
    passed_count: int = 0
    total_count: int = 0
    perf_ok: bool | None = None
    error: str = ""
    message: str = ""
    cpu_time_ms: float = 0.0
    memory_kb: float = 0.0


class InterviewStateResponse(BaseModel):
    """Current public state of an interview session."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str
    candidate_name: str
    target_company: str
    target_role: str
    interview_mode: str
    difficulty: str
    interview_phase: str
    current_turn: int
    total_turns: int
    current_question: str
    current_question_type: str | None = None
    current_problem_id: str | None = None
    problem: PublicProblemView | None = None
    execution_attempts: int = 0
    infra_retries: int = 0
    execution_result: ExecutionPublicSummary | None = None
    is_complete: bool = False

# filepath: backend/app/graph/nodes/assessor.py
"""
PlaceMate — Assessor Node (Phase 7: AssessorService)
====================================================

WHY THIS FILE EXISTS:
    The Assessor is the FINAL node in the interview graph.  It runs
    after all questioning is complete and produces the structured
    hiring scorecard via ``AssessorService`` (deterministic mock fallback
    by default, or LLM-rated categories weighted by ``scoring_service``).

HOW IT CONNECTS:
    • workflow.py registers: graph.add_node("assessor", assessor_node)
    • The router sends us here when interview_phase == "assessment".
    • After this node runs, the graph reaches END — interview complete.

DATA FLOW:
    Reads:  messages, execution_history, code_submission, code_language,
            total_turns, target_company, target_role, interview_mode,
            difficulty, interview_summary, complexity_analysis, llm_calls
    Writes: rubric_scores, total_score, final_feedback, final_verdict,
            strengths, weaknesses, llm_calls, interview_phase, messages
"""

from __future__ import annotations

from typing import Any, Sequence

from langchain_core.messages import AIMessage, HumanMessage

from app.core.enums import Difficulty, InterviewMode, InterviewPhase
from app.schemas.report import InterviewScorecard
from app.services.assessor_prompts import MAX_TRANSCRIPT_TURNS
from app.services.assessor_service import AssessorRequest, get_assessor_service
from app.services.interviewer_prompts import CandidateTurn
from app.services.report_service import build_scorecard
from app.services.scoring_service import (
    evaluate_execution_evidence,
    score_mock_heuristic,
)

_AI_PREFIXES = ("[Interviewer] ", "[Debater] ")


def _build_fallback_scorecard(
    *,
    company: str,
    role: str,
    execution_history: Sequence[dict[str, Any]],
    code_submission: str,
    total_turns: int,
) -> InterviewScorecard:
    """Deterministic Phase-1 scorecard used in mock mode and on LLM fallback."""
    evidence = evaluate_execution_evidence(execution_history, code_submission)
    scoring = score_mock_heuristic(evidence=evidence, total_turns=total_turns)

    strengths: list[str] = []
    weaknesses: list[str] = []

    if evidence.any_pass:
        strengths.append("Code passes all test cases")
    if not evidence.has_evaluated_code and not evidence.code_not_scored:
        weaknesses.append("No code submission provided")
    if total_turns <= 2:
        weaknesses.append("Limited engagement with interview questions")
    if total_turns >= 5:
        strengths.append("Strong engagement and persistence")

    return build_scorecard(
        company=company,
        role=role,
        scoring=scoring,
        strengths=strengths,
        weaknesses=weaknesses,
    )


def _recent_turns(messages: Sequence[Any]) -> list[CandidateTurn]:
    turns: list[CandidateTurn] = []
    pending: str | None = None
    for message in messages:
        if isinstance(message, AIMessage):
            content = getattr(message, "content", "")
            text = content if isinstance(content, str) else str(content)
            for prefix in _AI_PREFIXES:
                if text.startswith(prefix):
                    text = text[len(prefix) :]
                    break
            pending = text
        elif isinstance(message, HumanMessage) and pending is not None:
            content = getattr(message, "content", "")
            ans = content if isinstance(content, str) else str(content)
            turns.append(CandidateTurn(question=pending, answer=ans))
            pending = None
    return turns[-MAX_TRANSCRIPT_TURNS:]


def _mode(state: dict) -> InterviewMode:
    value = state.get("interview_mode", InterviewMode.STANDARD.value)
    if isinstance(value, InterviewMode):
        return value
    try:
        return InterviewMode(value)
    except ValueError:
        return InterviewMode.STANDARD


def _difficulty(state: dict) -> Difficulty:
    value = state.get("difficulty", Difficulty.MEDIUM.value)
    if isinstance(value, Difficulty):
        return value
    try:
        return Difficulty(value)
    except ValueError:
        return Difficulty.MEDIUM


def assessor_node(state: dict) -> dict:
    """Produce the final hiring scorecard via ``AssessorService``."""
    execution_history: list = state.get("execution_history", [])
    code_submission: str = state.get("code_submission", "") or ""
    total_turns: int = state.get("total_turns", 0)
    company: str = state.get("target_company", "Unknown")
    role: str = state.get("target_role", "Software Engineer")

    fallback = _build_fallback_scorecard(
        company=company,
        role=role,
        execution_history=execution_history,
        code_submission=code_submission,
        total_turns=total_turns,
    )

    request = AssessorRequest(
        company=company,
        role=role,
        mode=_mode(state),
        difficulty=_difficulty(state),
        total_turns=total_turns,
        fallback=fallback,
        turns=_recent_turns(state.get("messages", [])),
        interview_summary=state.get("interview_summary", "") or "",
        code_submission=code_submission,
        code_language=state.get("code_language", "python") or "python",
        execution_history=execution_history,
        complexity_analysis=state.get("complexity_analysis", "") or "",
        llm_calls_so_far=state.get("llm_calls", 0) or 0,
    )
    result = get_assessor_service().assess(request)
    card = result.scorecard

    ai_message = AIMessage(content=f"[Assessor]\n{card.final_feedback}")

    return {
        "rubric_scores": card.rubric_scores,
        "total_score": card.total_score,
        "final_feedback": card.final_feedback,
        "final_verdict": card.verdict.value,
        "strengths": list(card.strengths),
        "weaknesses": list(card.weaknesses),
        "llm_calls": (state.get("llm_calls", 0) or 0) + result.llm_calls_used,
        "interview_phase": InterviewPhase.COMPLETE.value,
        "messages": [ai_message],
    }

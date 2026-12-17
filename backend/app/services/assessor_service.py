# filepath: backend/app/services/assessor_service.py
"""
PlaceMate — Assessor Service (Step 7.3)
=======================================

Produces the final structured hiring scorecard for a completed interview.
This is the ONLY service that calls the Assessor LLM.

DETERMINISTIC VS GENERATED
──────────────────────────
• The LLM outputs normalized 0–10 category ratings, strengths, weaknesses, and
  a short summary (``AssessmentDraft``, ``extra="forbid"``).
• ``scoring_service`` owns rubric weights, D2 ``code_not_scored`` rescaling,
  execution-backed correctness bounds, ``total_score``, and ``verdict``.
• Numeric rubric weights and hidden tests NEVER reach any prompt.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any, Mapping, Sequence

from app.core.config import Settings, get_settings
from app.core.enums import Difficulty, InterviewMode
from app.schemas.report import InterviewScorecard
from app.services.assessor_prompts import (
    AssessmentDraft,
    AssessorOutputError,
    AssessorPromptBuildError,
    ExecutionSummaryItem,
    build_assessor_prompts,
    parse_assessment_draft,
)
from app.services.interviewer_prompts import CandidateTurn
from app.services.question_service import MAX_LLM_CALLS_PER_SESSION
from app.services.report_service import build_scorecard
from app.services.scoring_service import (
    evaluate_execution_evidence,
    score_from_ratings,
)
from app.tools.llm_client import (
    LLMAuthError,
    LLMBadOutput,
    LLMConfigurationError,
    LLMError,
    LLMInterface,
    LLMQuotaExceeded,
    LLMRequest,
    LLMTimeout,
    LLMUnavailable,
)

logger = logging.getLogger(__name__)

_RETRYABLE_ERRORS: tuple[type[LLMError], ...] = (
    LLMBadOutput,
    LLMTimeout,
    LLMUnavailable,
)

_NON_RETRYABLE_ERRORS: tuple[type[LLMError], ...] = (
    LLMQuotaExceeded,
    LLMAuthError,
    LLMConfigurationError,
)

_MAX_ATTEMPTS: int = 2
_UNSCORED_STATUSES: frozenset[str] = frozenset({"infra_error", "not_evaluated"})


# ── Value objects ────────────────────────────────────────────────────

@dataclass(frozen=True)
class AssessorRequest:
    """Everything the Assessor needs to produce one scorecard."""

    company: str
    role: str
    mode: InterviewMode
    difficulty: Difficulty
    total_turns: int
    fallback: InterviewScorecard
    turns: Sequence[CandidateTurn] = ()
    interview_summary: str = ""
    code_submission: str = ""
    code_language: str = "python"
    execution_history: Sequence[Mapping[str, Any]] = ()
    complexity_analysis: str = ""
    llm_calls_so_far: int = 0


@dataclass(frozen=True)
class AssessorResult:
    """Validated scorecard plus LLM source and call count."""

    scorecard: InterviewScorecard
    source: str  # "llm" | "fallback"
    llm_calls_used: int


# ── Service ──────────────────────────────────────────────────────────

class AssessorService:
    """Generate the hiring scorecard with deterministic fallback."""

    def __init__(
        self,
        llm: LLMInterface | None = None,
        settings: Settings | None = None,
        *,
        use_llm: bool | None = None,
        max_llm_calls: int = MAX_LLM_CALLS_PER_SESSION,
    ) -> None:
        self._llm = llm
        self._settings = settings or get_settings()
        self._max_llm_calls = max(0, int(max_llm_calls))
        self._use_llm = (
            use_llm
            if use_llm is not None
            else (llm is not None or self._settings.question_source == "llm")
        )

    def assess(self, request: AssessorRequest) -> AssessorResult:
        """Return the final ``InterviewScorecard``. Never raises on runtime errors."""
        if not self._use_llm or self._llm is None:
            return self._fallback(request, calls_used=0)

        if request.llm_calls_so_far >= self._max_llm_calls:
            logger.info(
                "event=assessor_call_cap_reached used=%d cap=%d",
                request.llm_calls_so_far,
                self._max_llm_calls,
            )
            return self._fallback(request, calls_used=0)

        evidence = evaluate_execution_evidence(
            request.execution_history,
            request.code_submission,
        )
        exec_items = _sanitize_execution_items(request.execution_history)

        try:
            bundle = build_assessor_prompts(
                company=request.company,
                role=request.role,
                mode=request.mode,
                difficulty=request.difficulty,
                total_turns=request.total_turns,
                turns=request.turns,
                interview_summary=request.interview_summary,
                code_submission=request.code_submission,
                code_language=request.code_language,
                execution_items=exec_items,
                code_not_scored=evidence.code_not_scored,
                complexity_analysis=request.complexity_analysis,
            )
        except AssessorPromptBuildError:
            logger.warning("event=assessor_prompt_build_failed")
            return self._fallback(request, calls_used=0)

        calls_used = 0
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            if request.llm_calls_so_far + calls_used >= self._max_llm_calls:
                break

            try:
                response = self._llm.generate_structured(
                    self._llm_request(bundle, attempt)
                )
            except LLMError as exc:
                calls_used += 1
                logger.warning(
                    "event=assessor_llm_error attempt=%d error=%s",
                    attempt,
                    type(exc).__name__,
                )
                if not isinstance(exc, _RETRYABLE_ERRORS):
                    break
                continue
            except Exception as exc:
                calls_used += 1
                logger.warning(
                    "event=assessor_llm_crash attempt=%d error=%s",
                    attempt,
                    type(exc).__name__,
                )
                break

            calls_used += 1

            if response.data is None:
                logger.warning(
                    "event=assessor_unparseable_output attempt=%d",
                    attempt,
                )
                continue

            try:
                draft = parse_assessment_draft(response.data)
            except AssessorOutputError:
                logger.warning(
                    "event=assessor_invalid_output attempt=%d",
                    attempt,
                )
                continue

            scoring = score_from_ratings(
                draft.ratings_dict(),
                evidence=evidence,
            )
            card = build_scorecard(
                company=request.company,
                role=request.role,
                scoring=scoring,
                strengths=draft.strengths,
                weaknesses=draft.weaknesses,
                summary=draft.summary,
            )
            logger.info(
                "event=assessor_from_llm verdict=%s score=%.1f attempts=%d",
                card.verdict.value,
                card.total_score,
                calls_used,
            )
            return AssessorResult(
                scorecard=card,
                source="llm",
                llm_calls_used=calls_used,
            )

        logger.info("event=assessor_fallback calls=%d", calls_used)
        return self._fallback(request, calls_used=calls_used)

    # ── Internals ───────────────────────────────────────────────────

    def _llm_request(self, bundle: Any, attempt: int) -> LLMRequest:
        return LLMRequest(
            system_prompt=bundle.system,
            user_prompt=bundle.user,
            response_schema=AssessmentDraft.model_json_schema(),
            max_output_tokens=self._settings.llm_max_output_tokens,
            timeout_s=self._settings.llm_read_timeout_s,
            tags={"role": "assessor", "attempt": str(attempt)},
        )

    def _fallback(
        self,
        request: AssessorRequest,
        *,
        calls_used: int,
    ) -> AssessorResult:
        return AssessorResult(
            scorecard=request.fallback,
            source="fallback",
            llm_calls_used=calls_used,
        )


def _sanitize_execution_items(
    execution_history: Sequence[Mapping[str, Any]],
) -> list[ExecutionSummaryItem]:
    items: list[ExecutionSummaryItem] = []
    for entry in execution_history:
        status = str(entry.get("status") or "unknown")
        if status in _UNSCORED_STATUSES:
            continue
        items.append(
            ExecutionSummaryItem(
                status=status,
                passed_count=int(entry.get("passed_count") or 0),
                total_count=int(entry.get("total_count") or 0),
                perf_ok=entry.get("perf_ok"),
                error=str(entry.get("error") or ""),
            )
        )
    return items


# ── Singleton / test seam ────────────────────────────────────────────

_cached_service: AssessorService | None = None
_service_override: AssessorService | None = None


def get_assessor_service() -> AssessorService:
    """Return the cached assessor service, building the LLM eagerly if enabled."""
    global _cached_service, _service_override
    if _service_override is not None:
        return _service_override
    if _cached_service is None:
        settings = get_settings()
        llm: LLMInterface | None = None
        if settings.question_source == "llm":
            from app.tools import get_llm_provider

            llm = get_llm_provider(settings)
        _cached_service = AssessorService(llm=llm, settings=settings)
    return _cached_service


def set_assessor_service(service: AssessorService | None) -> None:
    """Test seam: override the singleton returned by ``get_assessor_service``."""
    global _service_override, _cached_service
    _service_override = service
    if service is None:
        _cached_service = None


def reset_assessor_service() -> None:
    """Drop both override and cached default (test isolation)."""
    global _service_override, _cached_service
    _service_override = None
    _cached_service = None

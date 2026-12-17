# filepath: backend/app/services/debater_service.py
"""
PlaceMate — Debater Service (Step 6.2)
======================================

Produces the adversarial follow-up challenge after code execution.
This is the ONLY service that calls the Debater LLM.

DETERMINISTIC VS GENERATED
──────────────────────────
The graph and ``debater_node`` still own ``optimization_probe_done`` (D3),
``follow_up_count``, ``is_follow_up_pass_through``, and routing.  The LLM only
generates the follow-up challenge text and complexity analysis, strictly
validated against ``DebaterDraft`` (``extra="forbid"``).

FALLBACK & RESILIENCE
─────────────────────
• Mock mode, exhausted session call budget, or any runtime LLM error falls
  back deterministically to ``DebaterRequest.fallback``.
• Retries once on ``LLMBadOutput``, ``LLMTimeout``, ``LLMUnavailable``,
  unparseable JSON, or ``DebaterOutputError`` (2 attempts max).
• Never retries ``LLMQuotaExceeded``, ``LLMAuthError``, or
  ``LLMConfigurationError``.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from app.core.config import Settings, get_settings
from app.core.enums import Difficulty, InterviewMode
from app.services import problem_bank as _default_problem_bank
from app.services.debater_prompts import (
    DebaterDraft,
    DebaterOutputError,
    DebaterPromptBuildError,
    build_debater_prompts,
    parse_debater_draft,
)
from app.services.question_service import MAX_LLM_CALLS_PER_SESSION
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


# ── Value objects ────────────────────────────────────────────────────

@dataclass(frozen=True)
class FallbackChallenge:
    """Deterministic Phase-1 challenge + complexity analysis for fallback."""

    challenge: str
    analysis: str


@dataclass(frozen=True)
class DebaterRequest:
    """Everything the service needs for ONE follow-up challenge."""

    mode: InterviewMode
    difficulty: Difficulty
    execution_status: str
    fallback: FallbackChallenge
    code_submission: str = ""
    code_language: str = "python"
    execution_error: str = ""
    perf_ok: bool | None = None
    passed_tests: int | None = None
    total_tests: int | None = None
    follow_up_count: int = 0
    candidate_answer: str = ""
    company: str = ""
    role: str = ""
    problem_id: str | None = None
    llm_calls_so_far: int = 0


@dataclass(frozen=True)
class DebaterResult:
    """Challenge text + complexity analysis + bookkeeping."""

    challenge: str
    complexity_analysis: str
    source: str  # "llm" | "fallback"
    llm_calls_used: int


# ── Service ──────────────────────────────────────────────────────────

class DebaterService:
    """Generate one adversarial follow-up challenge with deterministic fallback."""

    def __init__(
        self,
        llm: LLMInterface | None = None,
        settings: Settings | None = None,
        problem_bank: Any | None = None,
        *,
        use_llm: bool | None = None,
        max_llm_calls: int = MAX_LLM_CALLS_PER_SESSION,
    ) -> None:
        self._llm = llm
        self._settings = settings or get_settings()
        self._problem_bank = (
            problem_bank if problem_bank is not None else _default_problem_bank
        )
        self._max_llm_calls = max(0, int(max_llm_calls))
        self._use_llm = (
            use_llm
            if use_llm is not None
            else (llm is not None or self._settings.question_source == "llm")
        )

    def get_challenge(self, request: DebaterRequest) -> DebaterResult:
        """Return the follow-up challenge. Never raises on runtime errors."""
        if not self._use_llm or self._llm is None:
            return self._fallback(request, calls_used=0)

        if request.llm_calls_so_far >= self._max_llm_calls:
            logger.info(
                "event=debater_call_cap_reached used=%d cap=%d",
                request.llm_calls_so_far,
                self._max_llm_calls,
            )
            return self._fallback(request, calls_used=0)

        problem_title, problem_statement = self._public_problem_context(
            request.problem_id
        )

        try:
            bundle = build_debater_prompts(
                mode=request.mode,
                difficulty=request.difficulty,
                execution_status=request.execution_status,
                code_submission=request.code_submission,
                code_language=request.code_language,
                execution_error=request.execution_error,
                perf_ok=request.perf_ok,
                passed_tests=request.passed_tests,
                total_tests=request.total_tests,
                follow_up_count=request.follow_up_count,
                candidate_answer=request.candidate_answer,
                company=request.company,
                role=request.role,
                problem_title=problem_title,
                problem_statement=problem_statement,
            )
        except DebaterPromptBuildError:
            logger.warning(
                "event=debater_prompt_build_failed status=%s",
                request.execution_status,
            )
            return self._fallback(request, calls_used=0)

        calls_used = 0
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            if request.llm_calls_so_far + calls_used >= self._max_llm_calls:
                break

            try:
                response = self._llm.generate_structured(
                    self._llm_request(bundle, request, attempt)
                )
            except LLMError as exc:
                calls_used += 1
                logger.warning(
                    "event=debater_llm_error status=%s attempt=%d error=%s",
                    request.execution_status,
                    attempt,
                    type(exc).__name__,
                )
                if not isinstance(exc, _RETRYABLE_ERRORS):
                    break
                continue
            except Exception as exc:
                calls_used += 1
                logger.warning(
                    "event=debater_llm_crash status=%s attempt=%d error=%s",
                    request.execution_status,
                    attempt,
                    type(exc).__name__,
                )
                break

            calls_used += 1

            if response.data is None:
                logger.warning(
                    "event=debater_unparseable_output status=%s attempt=%d",
                    request.execution_status,
                    attempt,
                )
                continue

            try:
                draft = parse_debater_draft(response.data)
            except DebaterOutputError:
                logger.warning(
                    "event=debater_invalid_output status=%s attempt=%d",
                    request.execution_status,
                    attempt,
                )
                continue

            logger.info(
                "event=debater_from_llm status=%s attempts=%d",
                request.execution_status,
                calls_used,
            )
            return DebaterResult(
                challenge=draft.challenge,
                complexity_analysis=draft.complexity_analysis,
                source="llm",
                llm_calls_used=calls_used,
            )

        logger.info(
            "event=debater_fallback status=%s calls=%d",
            request.execution_status,
            calls_used,
        )
        return self._fallback(request, calls_used=calls_used)

    # ── Internals ───────────────────────────────────────────────────

    def _public_problem_context(self, problem_id: str | None) -> tuple[str, str]:
        """Read ONLY public title and statement — never hidden or perf tests."""
        if not problem_id:
            return "", ""
        spec = self._problem_bank.get(problem_id)
        if spec is None:
            return "", ""
        return str(getattr(spec, "title", "")), str(getattr(spec, "statement", ""))

    def _llm_request(
        self,
        bundle: Any,
        request: DebaterRequest,
        attempt: int,
    ) -> LLMRequest:
        return LLMRequest(
            system_prompt=bundle.system,
            user_prompt=bundle.user,
            response_schema=DebaterDraft.model_json_schema(),
            max_output_tokens=self._settings.llm_max_output_tokens,
            timeout_s=self._settings.llm_read_timeout_s,
            tags={
                "role": "debater",
                "execution_status": request.execution_status,
                "attempt": str(attempt),
            },
        )

    def _fallback(
        self,
        request: DebaterRequest,
        *,
        calls_used: int,
    ) -> DebaterResult:
        return DebaterResult(
            challenge=request.fallback.challenge,
            complexity_analysis=request.fallback.analysis,
            source="fallback",
            llm_calls_used=calls_used,
        )


# ── Singleton / test seam ────────────────────────────────────────────

_cached_service: DebaterService | None = None
_service_override: DebaterService | None = None


def get_debater_service() -> DebaterService:
    """Return the cached debater service, building the LLM eagerly if enabled."""
    global _cached_service, _service_override
    if _service_override is not None:
        return _service_override
    if _cached_service is None:
        settings = get_settings()
        llm: LLMInterface | None = None
        if settings.question_source == "llm":
            from app.tools import get_llm_provider

            llm = get_llm_provider(settings)
        _cached_service = DebaterService(
            llm=llm,
            settings=settings,
            problem_bank=_default_problem_bank,
        )
    return _cached_service


def set_debater_service(service: DebaterService | None) -> None:
    """Test seam: override the singleton returned by ``get_debater_service``."""
    global _service_override, _cached_service
    _service_override = service
    if service is None:
        _cached_service = None


def reset_debater_service() -> None:
    """Drop both override and cached default (test isolation)."""
    global _service_override, _cached_service
    _service_override = None
    _cached_service = None

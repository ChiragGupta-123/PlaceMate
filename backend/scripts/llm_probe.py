# filepath: backend/scripts/llm_probe.py
"""
PlaceMate — One-Off Gemini LLM Probe (Step 4.5)
===============================================

Run manually from ``backend/`` when verifying a real Gemini configuration:

    py -3.13 -m scripts.llm_probe

Reads settings from ``backend/.env``, requires ``llm_provider == "gemini"``,
and asks ``QuestionService`` for one intro (behavioral), one technical, and
one coding question using FAKE candidate data only.

Hard safeguards:
• Never prints API keys, system/user prompts, or unvalidated raw responses.
• Caps total LLM calls at 6 (``MAX_PROBE_CALLS``) across the entire run.
• Must never be imported by ``app/`` or executed by ``pytest``.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any, Sequence

from pydantic import ValidationError

from app.core.config import Settings
from app.core.enums import Difficulty, InterviewMode, InterviewPhase, QuestionType
from app.services import problem_bank
from app.services.question_service import (
    FallbackQuestion,
    QuestionRequest,
    QuestionService,
)
from app.tools import get_llm_provider
from app.tools.llm_client import (
    LLMConfigurationError,
    LLMError,
    LLMInterface,
    LLMRequest,
    LLMResponse,
)

MAX_PROBE_CALLS: int = 6
_BACKEND_ENV: Path = Path(__file__).resolve().parents[1] / ".env"

FAKE_COMPANY: str = "ExampleCorp"
FAKE_ROLE: str = "Software Engineer"
FAKE_CANDIDATE_NAME: str = "Test Candidate"


@dataclass(frozen=True)
class ProbeOutcome:
    """Sanitized per-question probe summary safe to print."""

    phase: InterviewPhase
    question_type: QuestionType
    question: str
    problem_id: str | None
    source: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    error_class: str | None = None


class _ProbeLLMWrapper:
    """Observes token/latency telemetry and enforces a hard total-call cap."""

    def __init__(self, inner: LLMInterface, max_calls: int = MAX_PROBE_CALLS) -> None:
        self._inner = inner
        self.max_calls = max_calls
        self.total_calls: int = 0
        self.provider: str = getattr(inner, "provider", "unknown")
        self.model: str = getattr(inner, "model", "unknown")
        self.reset_turn()

    def reset_turn(self) -> None:
        self.turn_calls: int = 0
        self.latency_ms: float = 0.0
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.last_error_class: str | None = None

    def generate_structured(self, request: LLMRequest) -> LLMResponse:
        if self.total_calls >= self.max_calls:
            self.last_error_class = "ProbeCallLimitReached"
            raise LLMConfigurationError(
                f"probe call limit ({self.max_calls}) reached"
            )

        self.total_calls += 1
        self.turn_calls += 1
        try:
            response = self._inner.generate_structured(request)
        except LLMError as exc:
            self.last_error_class = type(exc).__name__
            raise
        except Exception as exc:
            self.last_error_class = type(exc).__name__
            raise

        self.latency_ms = round(self.latency_ms + float(response.latency_ms), 1)
        self.input_tokens += int(response.input_tokens)
        self.output_tokens += int(response.output_tokens)
        if response.data is None:
            self.last_error_class = "InvalidJSON"
        return response


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the probe, enforcing the 6-call ceiling."""
    parser = argparse.ArgumentParser(
        description="Run a bounded 3-question probe against the Gemini adapter.",
    )
    parser.add_argument(
        "--max-calls",
        type=int,
        default=MAX_PROBE_CALLS,
        help=f"Maximum total LLM calls across all questions (1..{MAX_PROBE_CALLS}).",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=_BACKEND_ENV,
        help="Path to the .env file to load settings from (defaults to backend/.env).",
    )
    args = parser.parse_args(argv)
    if args.max_calls < 1 or args.max_calls > MAX_PROBE_CALLS:
        parser.error(f"--max-calls must be between 1 and {MAX_PROBE_CALLS}")
    return args


def validate_probe_settings(settings: Settings) -> None:
    """Require Gemini provider, model, and API key before making any call."""
    if settings.llm_provider != "gemini":
        raise ValueError(
            f"LLM probe requires LLM_PROVIDER='gemini' (got {settings.llm_provider!r})."
        )
    secret = (
        settings.llm_api_key.get_secret_value().strip()
        if settings.llm_api_key is not None
        else ""
    )
    if not secret:
        raise ValueError("LLM_API_KEY must be set for LLM_PROVIDER='gemini'.")
    model = (settings.llm_model or "").strip()
    if not model or model == "fake-model":
        raise ValueError("LLM_MODEL must be set for LLM_PROVIDER='gemini'.")


def load_probe_settings(env_file: Path | None = None) -> Settings:
    """Load Settings from backend/.env (or given env_file) and validate for probe."""
    target = env_file if env_file is not None else _BACKEND_ENV
    try:
        settings = Settings(_env_file=target)
    except ValidationError as exc:
        raise ValueError(
            f"Invalid settings in {target.name}: check LLM_PROVIDER, LLM_MODEL, and LLM_API_KEY."
        ) from None
    validate_probe_settings(settings)
    return settings


def _probe_specs() -> list[tuple[InterviewPhase, QuestionType, FallbackQuestion]]:
    """Deterministic fake-data probe specs for intro, technical, and coding."""
    bank_ids = problem_bank.all_ids()
    fallback_problem_id = bank_ids[0] if bank_ids else None
    return [
        (
            InterviewPhase.INTRO,
            QuestionType.BEHAVIORAL,
            FallbackQuestion(
                text=(
                    f"Tell me about your background and why you want to join "
                    f"{FAKE_COMPANY} as a {FAKE_ROLE}."
                ),
                question_type=QuestionType.BEHAVIORAL,
                problem_id=None,
            ),
        ),
        (
            InterviewPhase.TECHNICAL,
            QuestionType.TECHNICAL,
            FallbackQuestion(
                text="Explain how a hash table resolves collisions and its time complexity.",
                question_type=QuestionType.TECHNICAL,
                problem_id=None,
            ),
        ),
        (
            InterviewPhase.CODING,
            QuestionType.CODING,
            FallbackQuestion(
                text="Solve the selected coding problem and explain your approach.",
                question_type=QuestionType.CODING,
                problem_id=fallback_problem_id,
            ),
        ),
    ]


def run_probe(
    *,
    llm: LLMInterface,
    settings: Settings,
    max_calls: int = MAX_PROBE_CALLS,
    bank: Any = problem_bank,
) -> tuple[list[ProbeOutcome], int]:
    """Execute the 3-question probe with QuestionService under the call cap."""
    capped = max(1, min(int(max_calls), MAX_PROBE_CALLS))
    wrapper = _ProbeLLMWrapper(llm, max_calls=capped)
    service = QuestionService(
        llm=wrapper,
        settings=settings,
        problem_bank=bank,
        use_llm=True,
        max_llm_calls=capped,
    )

    outcomes: list[ProbeOutcome] = []
    covered_topics: list[str] = []
    used_problem_ids: list[str] = []

    for turn, (phase, expected_type, fallback) in enumerate(_probe_specs()):
        wrapper.reset_turn()
        request = QuestionRequest(
            phase=phase,
            mode=InterviewMode.STANDARD,
            company=FAKE_COMPANY,
            role=FAKE_ROLE,
            difficulty=Difficulty.MEDIUM,
            candidate_name=FAKE_CANDIDATE_NAME,
            current_turn=turn,
            expected_question_type=expected_type,
            fallback=fallback,
            covered_topics=list(covered_topics),
            used_problem_ids=list(used_problem_ids),
            llm_calls_so_far=wrapper.total_calls,
        )
        result = service.get_question(request)

        if result.topic and result.topic not in covered_topics:
            covered_topics.append(result.topic)
        if result.problem_id and result.problem_id not in used_problem_ids:
            used_problem_ids.append(result.problem_id)

        error_class: str | None = None
        if result.source == "fallback":
            if wrapper.last_error_class is not None:
                error_class = wrapper.last_error_class
            elif wrapper.total_calls >= capped and wrapper.turn_calls == 0:
                error_class = "ProbeCallLimitReached"
            else:
                error_class = "SchemaValidationError"

        outcomes.append(
            ProbeOutcome(
                phase=phase,
                question_type=result.question_type,
                question=result.text,
                problem_id=result.problem_id,
                source=result.source,
                latency_ms=wrapper.latency_ms,
                input_tokens=wrapper.input_tokens,
                output_tokens=wrapper.output_tokens,
                error_class=error_class,
            )
        )

    return outcomes, wrapper.total_calls


def _print_outcomes(outcomes: Sequence[ProbeOutcome], total_calls: int, max_calls: int) -> None:
    print(f"PlaceMate LLM Probe (calls={total_calls}/{max_calls})")
    print("-" * 60)
    for item in outcomes:
        print(f"phase        : {item.phase.value}")
        print(f"question_type: {item.question_type.value}")
        if item.problem_id:
            print(f"problem_id   : {item.problem_id}")
        print(f"source       : {item.source}")
        print(f"latency_ms   : {item.latency_ms:.1f}")
        print(f"tokens       : input={item.input_tokens}, output={item.output_tokens}")
        if item.error_class:
            print(f"error_class  : {item.error_class}")
        print(f"question     : {item.question}")
        print("-" * 60)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        settings = load_probe_settings(args.env_file)
        llm = get_llm_provider(settings)
    except (ValueError, LLMConfigurationError) as exc:
        print(f"Probe aborted: {exc}", file=sys.stderr)
        return 1

    outcomes, total_calls = run_probe(
        llm=llm,
        settings=settings,
        max_calls=args.max_calls,
    )
    _print_outcomes(outcomes, total_calls, args.max_calls)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

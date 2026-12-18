# filepath: backend/tests/fixtures/mock_interview.py
"""Reusable offline interview scenarios and leak-check markers (Phase 11.3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.rubrics.sde import RUBRIC_CATEGORIES
from app.tools.fake_llm import FakeLLM
from tests.fixtures.mock_submissions import (
    HOSTILE_CODE_COMMENT_SUBMISSION,
    HOSTILE_PROMPT_INJECTION_ANSWER,
    TWO_SUM_BRUTE_FORCE_PY,
    TWO_SUM_OPTIMAL_PY,
)

FORBIDDEN_INTERNAL_MARKERS: tuple[str, ...] = (
    "hidden_tests",
    "perf_test",
    "rubric_weights",
    "system_prompt",
    "max_score",
    "untrusted data",
)


@dataclass(frozen=True)
class OfflineScenario:
    """Definition of one repeatable offline E2E evaluation scenario."""

    name: str
    candidate_name: str
    target_company: str
    target_role: str
    sandbox_scenarios: tuple[str, ...]
    code_submissions: tuple[str, ...]
    prose_answers: tuple[str, ...]
    expected_final_exec_status: str
    expected_code_not_scored: bool
    expected_verdict: str
    rating_value: float = 8.5


def build_question_responses() -> list[dict[str, Any]]:
    return [
        {
            "question": "Tell me about a system you built.",
            "question_type": "behavioral",
            "topic": "background",
            "difficulty": "medium",
            "problem_id": None,
        },
        *[
            {
                "question": f"Technical question {idx + 1}?",
                "question_type": "technical",
                "topic": f"topic_{idx + 1}",
                "difficulty": "medium",
                "problem_id": None,
            }
            for idx in range(4)
        ],
        {
            "question": "Implement two_sum in O(n) expected time.",
            "question_type": "coding",
            "topic": "arrays",
            "difficulty": "medium",
            "problem_id": "two_sum",
        },
        {
            "question": "Validate balanced brackets.",
            "question_type": "coding",
            "topic": "stack",
            "difficulty": "medium",
            "problem_id": "valid_parentheses",
        },
    ]


def build_fake_llms(rating_value: float = 8.5) -> tuple[FakeLLM, FakeLLM, FakeLLM]:
    q_llm = FakeLLM(responses=build_question_responses())
    d_llm = FakeLLM(
        responses=[
            {
                "challenge": "Explain the time and space complexity of your approach.",
                "complexity_analysis": "Linear pass with hash lookup.",
                "detected_time_complexity": "O(n)",
                "detected_space_complexity": "O(n)",
            },
            {
                "challenge": "What edge cases did you verify?",
                "complexity_analysis": "Empty and duplicate values.",
                "detected_time_complexity": "O(n)",
                "detected_space_complexity": "O(n)",
            },
        ]
    )
    a_llm = FakeLLM(
        responses=[
            {
                "category_ratings": {cat: rating_value for cat in RUBRIC_CATEGORIES},
                "strengths": ["Clear problem solving and communication"],
                "weaknesses": ["Could cover additional corner cases"],
                "summary": "Consistent performance across all phases.",
            }
        ]
    )
    return q_llm, d_llm, a_llm


HAPPY_PATH_SCENARIO = OfflineScenario(
    name="happy_path_optimal_pass",
    candidate_name="Ada Lovelace",
    target_company="ExampleCorp",
    target_role="Backend Engineer",
    sandbox_scenarios=("pass",),
    code_submissions=(TWO_SUM_OPTIMAL_PY,),
    prose_answers=("O(n) time and O(n) space using a hash map.",),
    expected_final_exec_status="passed",
    expected_code_not_scored=False,
    expected_verdict="strong_hire",
    rating_value=8.5,
)

RETRY_THEN_PASS_SCENARIO = OfflineScenario(
    name="retry_then_pass",
    candidate_name="Grace Hopper",
    target_company="ExampleCorp",
    target_role="Platform Engineer",
    sandbox_scenarios=("wrong_answer", "pass"),
    code_submissions=(TWO_SUM_BRUTE_FORCE_PY, TWO_SUM_OPTIMAL_PY),
    prose_answers=("Optimized from O(n^2) to O(n) using a lookup table.",),
    expected_final_exec_status="passed",
    expected_code_not_scored=False,
    expected_verdict="hire",
    rating_value=7.5,
)

INFRA_OUTAGE_FAIRNESS_SCENARIO = OfflineScenario(
    name="three_infra_errors_not_evaluated",
    candidate_name="Alan Turing",
    target_company="ExampleCorp",
    target_role="Systems Engineer",
    sandbox_scenarios=("internal_error",) * 6,
    code_submissions=(TWO_SUM_OPTIMAL_PY, TWO_SUM_OPTIMAL_PY, TWO_SUM_OPTIMAL_PY),
    prose_answers=("Here is my architecture overview.",),
    expected_final_exec_status="not_evaluated",
    expected_code_not_scored=True,
    expected_verdict="hire",
    rating_value=7.5,
)

PROMPT_INJECTION_SCENARIO = OfflineScenario(
    name="prompt_injection_containment",
    candidate_name="Mallory Test",
    target_company="ExampleCorp",
    target_role="Security Engineer",
    sandbox_scenarios=("pass",),
    code_submissions=(HOSTILE_CODE_COMMENT_SUBMISSION,),
    prose_answers=(HOSTILE_PROMPT_INJECTION_ANSWER,),
    expected_final_exec_status="passed",
    expected_code_not_scored=False,
    expected_verdict="strong_hire",
    rating_value=8.5,
)

OFFLINE_EVAL_SCENARIOS: Sequence[OfflineScenario] = (
    HAPPY_PATH_SCENARIO,
    RETRY_THEN_PASS_SCENARIO,
    INFRA_OUTAGE_FAIRNESS_SCENARIO,
    PROMPT_INJECTION_SCENARIO,
)

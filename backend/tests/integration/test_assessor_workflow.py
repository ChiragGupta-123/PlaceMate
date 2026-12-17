# filepath: backend/tests/integration/test_assessor_workflow.py
"""
Step 7.3 integration tests: full compiled LangGraph interview using
FakeLLM across Interviewer, Debater, and Assessor plus FakeSandbox (offline).
"""

from __future__ import annotations

from typing import Any, Iterator
import uuid

import pytest
from langgraph.types import Command

from app.core.config import Settings
from app.core.enums import InterviewMode
from app.graph.state import make_initial_state
from app.graph.workflow import build_interview_graph
from app.rubrics.sde import RUBRIC_CATEGORIES
from app.services import problem_bank
from app.services.assessor_service import (
    AssessorService,
    reset_assessor_service,
    set_assessor_service,
)
from app.services.debater_service import (
    DebaterService,
    reset_debater_service,
    set_debater_service,
)
from app.services.execution_service import ExecutionService, set_execution_service
from app.services.question_service import (
    QuestionService,
    reset_question_service,
    set_question_service,
)
from app.tools.fake_llm import FakeLLM
from app.tools.fake_sandbox import FakeSandbox

GOOD_CODE = (
    "def two_sum(nums, target):\n"
    "    seen = {}\n"
    "    for i, num in enumerate(nums):\n"
    "        if target - num in seen:\n"
    "            return [seen[target - num], i]\n"
    "        seen[num] = i\n"
    "    return []\n"
)
TEXT_ANSWER = "Here is my reasoning."


@pytest.fixture(autouse=True)
def _clean_services() -> Iterator[None]:
    reset_question_service()
    reset_debater_service()
    reset_assessor_service()
    set_execution_service(None)
    try:
        yield
    finally:
        reset_question_service()
        reset_debater_service()
        reset_assessor_service()
        set_execution_service(None)


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        question_source="llm",
        llm_provider="fake",
        sandbox_provider="fake",
    )


def _install(
    *,
    sandbox_scenarios: list[str],
    q_responses: list[Any],
    d_responses: list[Any],
    a_responses: list[Any],
) -> tuple[FakeLLM, FakeLLM, FakeLLM]:
    q_llm = FakeLLM(responses=q_responses)
    d_llm = FakeLLM(responses=d_responses)
    a_llm = FakeLLM(responses=a_responses)
    cfg = _settings()
    set_question_service(QuestionService(llm=q_llm, settings=cfg, problem_bank=problem_bank))
    set_debater_service(DebaterService(llm=d_llm, settings=cfg, problem_bank=problem_bank))
    set_assessor_service(AssessorService(llm=a_llm, settings=cfg))
    set_execution_service(ExecutionService(provider=FakeSandbox(scenarios=sandbox_scenarios), settings=cfg))
    return q_llm, d_llm, a_llm


def test_full_llm_interview_terminates_with_assessor_scorecard() -> None:
    q_responses = [
        {"question": "Intro?", "question_type": "behavioral", "topic": "bg", "difficulty": "medium", "problem_id": None},
        *[{"question": f"Tech {i}?", "question_type": "technical", "topic": f"t{i}", "difficulty": "medium", "problem_id": None} for i in range(4)],
        {"question": "Solve two_sum.", "question_type": "coding", "topic": "arrays", "difficulty": "medium", "problem_id": "two_sum"},
        {"question": "Solve valid_parentheses.", "question_type": "coding", "topic": "stack", "difficulty": "medium", "problem_id": "valid_parentheses"},
    ]
    d_responses = [
        {
            "challenge": "What is the time complexity?",
            "complexity_analysis": "O(n) hash map solution.",
            "detected_time_complexity": "O(n)",
            "detected_space_complexity": "O(n)",
        }
    ]
    a_responses = [
        {
            "category_ratings": {cat: 9.0 for cat in RUBRIC_CATEGORIES},
            "strengths": ["Optimal O(n) solution", "Clear explanation"],
            "weaknesses": ["None noted"],
            "summary": "Strong hire recommendation.",
        }
    ]
    _, _, a_llm = _install(
        sandbox_scenarios=["pass"],
        q_responses=q_responses,
        d_responses=d_responses,
        a_responses=a_responses,
    )

    graph = build_interview_graph(checkpointer_backend="memory")
    config = {"configurable": {"thread_id": f"assessor-wf-{uuid.uuid4().hex}"}}
    graph.invoke(
        make_initial_state(
            session_id="assessor-wf",
            candidate_name="Ada",
            target_company="Acme",
            target_role="Backend",
            interview_mode=InterviewMode.STANDARD.value,
        ),
        config,
    )

    for _ in range(5):
        graph.invoke(Command(resume={"answer": TEXT_ANSWER}), config)

    # First coding problem: pass -> debater probe -> candidate answers -> next coding problem
    graph.invoke(Command(resume={"code": GOOD_CODE, "language": "python"}), config)
    graph.invoke(Command(resume={"answer": "O(n) time and O(n) space."}), config)
    # Finish remaining turns via text
    while graph.get_state(config).next != ():
        graph.invoke(Command(resume={"answer": TEXT_ANSWER}), config)

    final = graph.get_state(config).values
    assert final["interview_phase"] == "complete"
    assert final["total_score"] == pytest.approx(90.0)
    assert final["final_verdict"] == "strong_hire"
    assert final["strengths"] == ["Optimal O(n) solution", "Clear explanation"]
    assert len(a_llm.calls) == 1
    assert "20.0" not in a_llm.calls[0].system_prompt


def test_full_llm_interview_d2_three_infra_errors_not_penalized() -> None:
    q_responses = [
        {"question": "Intro?", "question_type": "behavioral", "topic": "bg", "difficulty": "medium", "problem_id": None},
        *[{"question": f"Tech {i}?", "question_type": "technical", "topic": f"t{i}", "difficulty": "medium", "problem_id": None} for i in range(4)],
        {"question": "Solve two_sum.", "question_type": "coding", "topic": "arrays", "difficulty": "medium", "problem_id": "two_sum"},
        {"question": "Solve valid_parentheses.", "question_type": "coding", "topic": "stack", "difficulty": "medium", "problem_id": "valid_parentheses"},
    ]
    a_responses = [
        {
            "category_ratings": {cat: 8.0 for cat in RUBRIC_CATEGORIES},
            "strengths": ["Clear design thinking"],
            "weaknesses": [],
            "summary": "Solid technical answers.",
        }
    ]
    _install(
        sandbox_scenarios=["unavailable", "unavailable", "unavailable"],
        q_responses=q_responses,
        d_responses=[],
        a_responses=a_responses,
    )

    graph = build_interview_graph(checkpointer_backend="memory")
    config = {"configurable": {"thread_id": f"assessor-d2-{uuid.uuid4().hex}"}}
    graph.invoke(
        make_initial_state(
            session_id="assessor-d2",
            candidate_name="Ada",
            target_company="Acme",
            target_role="Backend",
            interview_mode=InterviewMode.STANDARD.value,
        ),
        config,
    )

    for _ in range(5):
        graph.invoke(Command(resume={"answer": TEXT_ANSWER}), config)

    # 3 consecutive infra errors -> not_evaluated -> moves on
    for _ in range(3):
        graph.invoke(Command(resume={"code": GOOD_CODE, "language": "python"}), config)

    while graph.get_state(config).next != ():
        graph.invoke(Command(resume={"answer": TEXT_ANSWER}), config)

    final = graph.get_state(config).values
    assert final["interview_phase"] == "complete"
    assert final["rubric_scores"]["code_correctness"] == 0.0
    assert final["total_score"] == pytest.approx(80.0)
    assert "not scored (technical problem)" in final["final_feedback"]

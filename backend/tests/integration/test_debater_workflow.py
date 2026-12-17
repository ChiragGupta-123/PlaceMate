# filepath: backend/tests/integration/test_debater_workflow.py
"""
Step 6.2 integration tests: full compiled LangGraph cycle
(interviewer -> human_input -> executor -> debater -> human_input -> ...)
using FakeSandbox and FakeLLM (100% offline).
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
from app.services import problem_bank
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
SLOW_CODE = (
    "def two_sum(nums, target):\n"
    "    for i in range(len(nums)):\n"
    "        for j in range(i + 1, len(nums)):\n"
    "            if nums[i] + nums[j] == target:\n"
    "                return [i, j]\n"
    "    return []\n"
)
TEXT_ANSWER = "Here is my reasoning."


@pytest.fixture(autouse=True)
def _clean_services() -> Iterator[None]:
    reset_question_service()
    reset_debater_service()
    set_execution_service(None)
    try:
        yield
    finally:
        reset_question_service()
        reset_debater_service()
        set_execution_service(None)


def _llm_settings() -> Settings:
    return Settings(
        _env_file=None,
        question_source="llm",
        llm_provider="fake",
        sandbox_provider="fake",
    )


def _install(
    *,
    sandbox_scenarios: list[str],
    question_responses: list[Any],
    debater_responses: list[Any],
) -> tuple[FakeLLM, FakeLLM]:
    q_llm = FakeLLM(responses=question_responses)
    d_llm = FakeLLM(responses=debater_responses)
    set_question_service(
        QuestionService(
            llm=q_llm,
            settings=_llm_settings(),
            problem_bank=problem_bank,
        )
    )
    set_debater_service(
        DebaterService(
            llm=d_llm,
            settings=_llm_settings(),
            problem_bank=problem_bank,
        )
    )
    set_execution_service(
        ExecutionService(
            provider=FakeSandbox(scenarios=sandbox_scenarios),
            settings=_llm_settings(),
        )
    )
    return q_llm, d_llm


def _reach_coding(graph: Any, config: dict[str, Any]) -> None:
    for _ in range(5):
        graph.invoke(Command(resume={"answer": TEXT_ANSWER}), config)
    snap = graph.get_state(config)
    assert snap.values["current_question_type"] == "coding"


def test_slow_pass_optimize_uses_debater_llm_then_re_executes() -> None:
    q_responses = [
        {"question": "Intro?", "question_type": "behavioral", "topic": "bg", "difficulty": "medium", "problem_id": None},
        *[{"question": f"Tech {i}?", "question_type": "technical", "topic": f"t{i}", "difficulty": "medium", "problem_id": None} for i in range(4)],
        {"question": "Solve two_sum.", "question_type": "coding", "topic": "arrays", "difficulty": "medium", "problem_id": "two_sum"},
        {"question": "Solve valid_parentheses.", "question_type": "coding", "topic": "stack", "difficulty": "medium", "problem_id": "valid_parentheses"},
    ]
    d_responses = [
        {
            "challenge": "LLM optimize probe: can you remove the nested loop?",
            "complexity_analysis": "O(n^2) nested loops detected.",
            "detected_time_complexity": "O(n^2)",
            "detected_space_complexity": "O(1)",
        },
        {
            "challenge": "LLM fast probe: explain hash collision handling.",
            "complexity_analysis": "O(n) time and space.",
            "detected_time_complexity": "O(n)",
            "detected_space_complexity": "O(n)",
        },
    ]
    _, d_llm = _install(
        sandbox_scenarios=["slow", "pass"],
        question_responses=q_responses,
        debater_responses=d_responses,
    )

    graph = build_interview_graph(checkpointer_backend="memory")
    config = {"configurable": {"thread_id": f"deb-wf-{uuid.uuid4().hex}"}}
    graph.invoke(
        make_initial_state(
            session_id="deb-wf",
            candidate_name="Ada",
            target_company="Acme",
            target_role="Backend",
            interview_mode=InterviewMode.STANDARD.value,
        ),
        config,
    )
    _reach_coding(graph, config)

    # 1. Submit slow code -> executor -> debater (LLM optimize challenge)
    graph.invoke(Command(resume={"code": SLOW_CODE, "language": "python"}), config)
    snap = graph.get_state(config)
    assert snap.next == ("human_input",)
    assert snap.values["current_question"] == "LLM optimize probe: can you remove the nested loop?"
    assert snap.values["optimization_probe_done"] is True
    assert snap.values["follow_up_count"] == 1
    assert len(d_llm.calls) == 1

    # 2. Resubmit fast code -> pass (probe already done) -> next coding question
    graph.invoke(Command(resume={"code": GOOD_CODE, "language": "python"}), config)
    snap = graph.get_state(config)
    assert snap.next == ("human_input",)
    assert snap.values["current_problem_id"] == "valid_parentheses"
    assert len(d_llm.calls) == 1


def test_debater_llm_failure_falls_back_gracefully_inside_graph() -> None:
    q_responses = [
        {"question": "Intro?", "question_type": "behavioral", "topic": "bg", "difficulty": "medium", "problem_id": None},
        *[{"question": f"Tech {i}?", "question_type": "technical", "topic": f"t{i}", "difficulty": "medium", "problem_id": None} for i in range(4)],
        {"question": "Solve two_sum.", "question_type": "coding", "topic": "arrays", "difficulty": "medium", "problem_id": "two_sum"},
    ]
    _, d_llm = _install(
        sandbox_scenarios=["wrong_answer"],
        question_responses=q_responses,
        debater_responses=["{bad json", "{still bad json"],
    )

    graph = build_interview_graph(checkpointer_backend="memory")
    config = {"configurable": {"thread_id": f"deb-fb-{uuid.uuid4().hex}"}}
    graph.invoke(
        make_initial_state(
            session_id="deb-fb",
            candidate_name="Ada",
            target_company="Acme",
            target_role="Backend",
            interview_mode=InterviewMode.STANDARD.value,
        ),
        config,
    )
    _reach_coding(graph, config)

    graph.invoke(Command(resume={"code": SLOW_CODE, "language": "python"}), config)
    snap = graph.get_state(config)
    assert snap.next == ("human_input",)
    assert snap.values["execution_result"]["status"] == "failed"
    assert snap.values["current_question_type"] == "follow_up"
    assert "incorrect result" in snap.values["current_question"].lower()
    assert snap.values.get("optimization_probe_done") is not True
    assert len(d_llm.calls) == 2
    assert snap.values["llm_calls"] == 8  # 6 question calls + 2 debater retries

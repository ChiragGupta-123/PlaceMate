# filepath: backend/tests/unit/test_interview_service.py
"""
Step 8.2 tests: Interview/Code/Report API schemas and InterviewService
lifecycle with SQLite ORM persistence + real compiled LangGraph (offline).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator, Mapping

import pytest
from langgraph.types import Command
from pydantic import ValidationError

from app.core.config import Settings
from app.core.database import (
    create_db_engine,
    create_session_factory,
    init_db,
)
from app.core.enums import InterviewMode
from app.graph.state import make_initial_state
from app.graph.workflow import build_interview_graph
from app.models import ExecutionModel, InterviewModel, ReportModel, SubmissionModel
from app.schemas.code import SubmitCodeRequest
from app.schemas.interview import RespondRequest, StartInterviewRequest
from app.services.execution_service import ExecutionService, set_execution_service
from app.services.interview_service import (
    InterviewConflictError,
    InterviewNotFoundError,
    InterviewService,
)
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


class _TestGraphRunner:
    def __init__(self) -> None:
        self._graph = build_interview_graph(checkpointer_backend="memory")

    def start(
        self, *, initial_params: Mapping[str, Any], thread_id: str
    ) -> dict[str, Any]:
        state = make_initial_state(**initial_params)
        self._graph.invoke(state, {"configurable": {"thread_id": thread_id}})
        return dict(self._graph.get_state({"configurable": {"thread_id": thread_id}}).values)

    def resume(self, *, payload: Mapping[str, Any], thread_id: str) -> dict[str, Any]:
        self._graph.invoke(
            Command(resume=dict(payload)),
            {"configurable": {"thread_id": thread_id}},
        )
        return dict(self._graph.get_state({"configurable": {"thread_id": thread_id}}).values)

    def get_state(self, *, thread_id: str) -> dict[str, Any]:
        snap = self._graph.get_state({"configurable": {"thread_id": thread_id}})
        return dict(snap.values) if snap and snap.values else {}


@pytest.fixture(autouse=True)
def _sandbox_cleanup() -> Iterator[None]:
    set_execution_service(
        ExecutionService(
            provider=FakeSandbox(scenarios=["pass"]),
            settings=Settings(_env_file=None, sandbox_provider="fake"),
        )
    )
    try:
        yield
    finally:
        set_execution_service(None)


def test_request_schemas_reject_blank_and_extra_fields() -> None:
    with pytest.raises(ValidationError):
        StartInterviewRequest(
            candidate_name="   ",
            target_company="Acme",
            target_role="SWE",
        )
    with pytest.raises(ValidationError):
        StartInterviewRequest(
            candidate_name="Ada",
            target_company="Acme",
            target_role="SWE",
            extra_field="bad",  # type: ignore[call-arg]
        )
    with pytest.raises(ValidationError):
        RespondRequest(answer="   ")
    with pytest.raises(ValidationError):
        SubmitCodeRequest(code="  \n ")


def test_interview_service_full_lifecycle_and_redaction(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'svc.db').as_posix()}")
    init_db(engine)
    SessionFactory = create_session_factory(engine)
    svc = InterviewService(graph_runner=_TestGraphRunner())

    try:
        with SessionFactory() as db:
            with pytest.raises(InterviewNotFoundError):
                svc.get_interview_state(db, "missing-id")

            started = svc.start_interview(
                db,
                StartInterviewRequest(
                    candidate_name="Ada",
                    target_company="Acme",
                    target_role="Backend Engineer",
                    interview_mode=InterviewMode.STANDARD,
                ),
            )
            sid = started.session_id
            assert started.interview_phase == "intro"
            assert started.is_complete is False

            # Cannot submit code during intro/technical phases.
            with pytest.raises(InterviewConflictError):
                svc.submit_code(db, sid, SubmitCodeRequest(code=GOOD_CODE))

            # Cannot fetch report before assessment completes.
            with pytest.raises(InterviewConflictError):
                svc.get_report(db, sid)

            # Advance through intro + 4 technical turns -> coding phase.
            state = started
            for _ in range(5):
                state = svc.submit_answer(
                    db, sid, RespondRequest(answer="Detailed explanation.")
                )

            assert state.interview_phase == "coding"
            assert state.problem is not None
            assert state.problem.id == "two_sum"
            prob_dump = state.problem.model_dump()
            assert "hidden_tests" not in prob_dump
            assert "perf_test" not in prob_dump

            # Submit code -> executes via FakeSandbox and enters debater probe.
            code_resp = svc.submit_code(
                db, sid, SubmitCodeRequest(code=GOOD_CODE, language="python")
            )
            assert code_resp.execution_result is not None
            assert code_resp.execution_result.status == "passed"
            assert code_resp.current_question_type == "follow_up"

            # Finish remaining turns via text until complete.
            cur = svc.get_interview_state(db, sid)
            while not cur.is_complete:
                cur = svc.submit_answer(
                    db, sid, RespondRequest(answer="O(n) time and space.")
                )

            assert cur.interview_phase == "complete"

            # Cannot respond once complete.
            with pytest.raises(InterviewConflictError):
                svc.submit_answer(db, sid, RespondRequest(answer="late"))

            report = svc.get_report(db, sid)
            report_dump = report.model_dump()
            assert report.session_id == sid
            assert report.total_score > 0
            assert "max_score" not in report_dump
            assert db.get(InterviewModel, sid) is not None
            assert db.query(SubmissionModel).filter_by(interview_id=sid).count() >= 6
            assert db.query(ExecutionModel).filter_by(interview_id=sid).count() == 1
            assert db.query(ReportModel).filter_by(interview_id=sid).count() == 1
    finally:
        engine.dispose()

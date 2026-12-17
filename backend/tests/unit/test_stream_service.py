# filepath: backend/tests/unit/test_stream_service.py
"""
Phase 9 unit tests: SSE formatting, node-update event mapping, redaction,
and sanitized error handling.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator, Mapping

from app.core.database import create_db_engine, create_session_factory, init_db
from app.schemas.interview import RespondRequest, StartInterviewRequest
from app.services.interview_service import InterviewService, format_sse


def _parse_sse(raw_chunks: list[str]) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    for chunk in raw_chunks:
        lines = [line for line in chunk.strip().splitlines() if line]
        ev = ""
        data = {}
        for line in lines:
            if line.startswith("event: "):
                ev = line[len("event: ") :]
            elif line.startswith("data: "):
                data = json.loads(line[len("data: ") :])
        events.append((ev, data))
    return events


class _StubStreamRunner:
    def __init__(self, *, updates: list[dict[str, Any]], final_state: dict[str, Any], raise_exc: Exception | None = None) -> None:
        self._updates = updates
        self._final_state = final_state
        self._raise_exc = raise_exc

    def start(self, *, initial_params: Mapping[str, Any], thread_id: str) -> dict[str, Any]:
        return {
            "interview_phase": "intro",
            "current_turn": 1,
            "total_turns": 1,
            "current_question": "Welcome!",
            "current_question_type": "behavioral",
            "current_problem_id": None,
        }

    def resume(self, *, payload: Mapping[str, Any], thread_id: str) -> dict[str, Any]:
        return dict(self._final_state)

    def stream_resume(
        self, *, payload: Mapping[str, Any], thread_id: str
    ) -> Iterator[dict[str, Any]]:
        for item in self._updates:
            yield item
        if self._raise_exc is not None:
            raise self._raise_exc

    def get_state(self, *, thread_id: str) -> dict[str, Any]:
        return dict(self._final_state)


def test_format_sse_produces_standard_event_stream_frame() -> None:
    frame = format_sse("question", {"current_question": "Explain indexes."})
    assert frame == 'event: question\ndata: {"current_question": "Explain indexes."}\n\n'


def test_stream_maps_all_node_updates_and_redacts_internal_fields(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'stream_u.db').as_posix()}")
    init_db(engine)
    SessionFactory = create_session_factory(engine)

    updates = [
        {"human_input": {"candidate_answer": "code"}},
        {
            "executor": {
                "execution_result": {"status": "passed", "passed_count": 2, "total_count": 2, "perf_ok": True},
                "execution_attempts": 1,
                "infra_retries": 0,
            }
        },
        {
            "debater": {
                "current_question": "What is the complexity?",
                "current_question_type": "follow_up",
                "follow_up_count": 1,
                "complexity_analysis": "O(n) time.",
            }
        },
        {
            "interviewer": {
                "interview_phase": "coding",
                "current_turn": 1,
                "total_turns": 6,
                "current_question": "Solve two sum.",
                "current_question_type": "coding",
                "current_problem_id": "two_sum",
            }
        },
        {
            "assessor": {
                "total_score": 88.0,
                "final_verdict": "strong_hire",
                "rubric_scores": {"code_correctness": 20.0},
            }
        },
    ]
    final_state = {
        "interview_phase": "complete",
        "current_turn": 1,
        "total_turns": 6,
        "current_question": "",
        "current_question_type": None,
        "current_problem_id": "two_sum",
        "total_score": 88.0,
        "final_verdict": "strong_hire",
        "rubric_scores": {"code_correctness": 20.0},
        "final_feedback": "Great",
        "strengths": ["Fast"],
        "weaknesses": [],
        "execution_history": [{"status": "passed"}],
    }

    svc = InterviewService(
        graph_runner=_StubStreamRunner(updates=updates, final_state=final_state)
    )

    try:
        with SessionFactory() as db:
            started = svc.start_interview(
                db,
                StartInterviewRequest(
                    candidate_name="Ada",
                    target_company="Acme",
                    target_role="SWE",
                ),
            )
            stream_fn = svc.prepare_answer_stream(
                db, started.session_id, RespondRequest(answer="answer")
            )
            chunks = list(stream_fn())
            events = _parse_sse(chunks)

            assert [name for name, _ in events] == [
                "execution",
                "follow_up",
                "question",
                "report_ready",
                "state",
                "done",
            ]
            question_payload = dict(events)["question"]
            assert question_payload["problem"]["id"] == "two_sum"
            blob = json.dumps(events).lower()
            assert "hidden_tests" not in blob
            assert "perf_test" not in blob
            assert "max_score" not in blob
    finally:
        engine.dispose()


def test_stream_mid_flight_exception_emits_sanitized_error_event(tmp_path: Path) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'stream_err.db').as_posix()}")
    init_db(engine)
    SessionFactory = create_session_factory(engine)

    svc = InterviewService(
        graph_runner=_StubStreamRunner(
            updates=[],
            final_state={},
            raise_exc=RuntimeError("SECRET_INTERNAL_TOKEN_XYZ"),
        )
    )

    try:
        with SessionFactory() as db:
            started = svc.start_interview(
                db,
                StartInterviewRequest(
                    candidate_name="Ada",
                    target_company="Acme",
                    target_role="SWE",
                ),
            )
            stream_fn = svc.prepare_answer_stream(
                db, started.session_id, RespondRequest(answer="answer")
            )
            events = _parse_sse(list(stream_fn()))
            assert events == [("error", {"detail": "Stream execution failed."})]
            assert "SECRET_INTERNAL_TOKEN_XYZ" not in json.dumps(events)
    finally:
        engine.dispose()

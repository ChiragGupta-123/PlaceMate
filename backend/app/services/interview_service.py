# filepath: backend/app/services/interview_service.py
"""
PlaceMate — Interview Orchestration Service (Step 8.2)
======================================================

Coordinates SQLAlchemy persistence with the compiled LangGraph workflow
through ``InterviewGraphRunner`` (Protocol).  This module NEVER imports
``app.graph`` directly, preserving the service-layer import boundary.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Iterator, Mapping, Protocol, runtime_checkable
import uuid

from sqlalchemy.orm import Session

from app.core.enums import InterviewPhase, QuestionType
from app.models import (
    ExecutionModel,
    InterviewModel,
    ReportModel,
    SubmissionModel,
)
from app.schemas.code import SubmitCodeRequest, SubmitCodeResponse
from app.schemas.interview import (
    ExecutionPublicSummary,
    InterviewStateResponse,
    PublicExampleView,
    PublicProblemView,
    RespondRequest,
    StartInterviewRequest,
)
from app.schemas.report import ReportResponse
from app.services import problem_bank as _default_problem_bank

logger = logging.getLogger(__name__)


def format_sse(event: str, data: Mapping[str, Any]) -> str:
    """Format a single Server-Sent Event frame."""
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


class InterviewNotFoundError(LookupError):
    """Raised when the requested interview session does not exist."""


class InterviewConflictError(RuntimeError):
    """Raised when an action is invalid for the interview's current state."""


@runtime_checkable
class InterviewGraphRunner(Protocol):
    """Thin adapter contract injected from ``app/api/deps.py``."""

    def start(self, *, initial_params: Mapping[str, Any], thread_id: str) -> dict[str, Any]: ...

    def resume(self, *, payload: Mapping[str, Any], thread_id: str) -> dict[str, Any]: ...

    def stream_resume(
        self, *, payload: Mapping[str, Any], thread_id: str
    ) -> Iterator[dict[str, Any]]: ...

    def get_state(self, *, thread_id: str) -> dict[str, Any]: ...


class InterviewService:
    """Orchestrates interview lifecycle, DB persistence, and redaction."""

    def __init__(
        self,
        *,
        graph_runner: InterviewGraphRunner,
        problem_bank: Any = _default_problem_bank,
    ) -> None:
        self._graph = graph_runner
        self._problem_bank = problem_bank

    def start_interview(
        self,
        db: Session,
        payload: StartInterviewRequest,
    ) -> InterviewStateResponse:
        """Create a persisted interview session and advance to first interrupt."""
        session_id = uuid.uuid4().hex
        thread_id = session_id

        state = self._graph.start(
            initial_params={
                "session_id": session_id,
                "candidate_name": payload.candidate_name,
                "target_company": payload.target_company,
                "target_role": payload.target_role,
                "interview_mode": payload.interview_mode.value,
                "difficulty": payload.difficulty.value,
                "starting_phase": InterviewPhase.INTRO.value,
            },
            thread_id=thread_id,
        )

        interview = InterviewModel(
            id=session_id,
            thread_id=thread_id,
            candidate_name=payload.candidate_name,
            target_company=payload.target_company,
            target_role=payload.target_role,
            interview_mode=payload.interview_mode.value,
            difficulty=payload.difficulty.value,
            interview_phase=str(state.get("interview_phase", InterviewPhase.INTRO.value)),
            current_turn=int(state.get("current_turn", 0) or 0),
            total_turns=int(state.get("total_turns", 0) or 0),
            current_problem_id=state.get("current_problem_id"),
            is_complete=self._is_complete(state),
        )
        db.add(interview)
        self._persist_report_if_complete(db, interview, state)
        db.commit()
        db.refresh(interview)

        return self._state_response(interview, state)

    def get_interview_state(
        self,
        db: Session,
        session_id: str,
    ) -> InterviewStateResponse:
        """Return the current sanitized state for *session_id*."""
        interview = self._require_interview(db, session_id)
        state = self._graph.get_state(thread_id=interview.thread_id)
        if not state:
            state = self._state_from_model(interview)
        return self._state_response(interview, state)

    def submit_answer(
        self,
        db: Session,
        session_id: str,
        payload: RespondRequest,
    ) -> InterviewStateResponse:
        """Record candidate prose answer, resume the graph, and sync DB."""
        interview = self._require_interview(db, session_id)
        if interview.is_complete:
            raise InterviewConflictError("Interview is already complete.")

        submission = SubmissionModel(
            interview_id=interview.id,
            turn_number=interview.total_turns,
            answer_text=payload.answer,
            code="",
            language="python",
            problem_id=interview.current_problem_id,
        )
        db.add(submission)
        db.flush()

        new_state = self._graph.resume(
            payload={"answer": payload.answer, "language": "python"},
            thread_id=interview.thread_id,
        )
        self._sync_interview_from_state(interview, new_state)
        self._persist_report_if_complete(db, interview, new_state)
        db.commit()
        db.refresh(interview)

        return self._state_response(interview, new_state)

    def submit_code(
        self,
        db: Session,
        session_id: str,
        payload: SubmitCodeRequest,
    ) -> SubmitCodeResponse:
        """Record candidate code submission, execute via graph, and sync DB."""
        interview = self._require_interview(db, session_id)
        if interview.is_complete:
            raise InterviewConflictError("Interview is already complete.")

        current_state = self._graph.get_state(thread_id=interview.thread_id) or {}
        q_type = current_state.get("current_question_type")
        phase = current_state.get("interview_phase", interview.interview_phase)
        if phase != InterviewPhase.CODING.value and q_type not in (
            QuestionType.CODING.value,
            QuestionType.FOLLOW_UP.value,
        ):
            raise InterviewConflictError(
                "Current turn does not accept code submissions."
            )

        prev_history_len = len(current_state.get("execution_history") or [])
        problem_id = current_state.get("current_problem_id") or interview.current_problem_id

        submission = SubmissionModel(
            interview_id=interview.id,
            turn_number=interview.total_turns,
            answer_text=payload.answer,
            code=payload.code,
            language=payload.language,
            problem_id=problem_id,
        )
        db.add(submission)
        db.flush()

        new_state = self._graph.resume(
            payload={
                "code": payload.code,
                "language": payload.language,
                "answer": payload.answer,
            },
            thread_id=interview.thread_id,
        )

        new_history = list(new_state.get("execution_history") or [])
        raw_exec = new_state.get("execution_result")
        if len(new_history) > prev_history_len or isinstance(raw_exec, dict):
            exec_entry = new_history[-1] if len(new_history) > prev_history_len else raw_exec
            if isinstance(exec_entry, dict):
                db.add(
                    ExecutionModel(
                        interview_id=interview.id,
                        submission_id=submission.id,
                        problem_id=str(problem_id or "unknown"),
                        status=str(exec_entry.get("status") or "unknown"),
                        passed_count=int(exec_entry.get("passed_count") or 0),
                        total_count=int(exec_entry.get("total_count") or 0),
                        perf_ok=exec_entry.get("perf_ok"),
                        error=str(exec_entry.get("error") or ""),
                        cpu_time_ms=float(exec_entry.get("cpu_time_ms") or 0.0),
                        memory_kb=float(exec_entry.get("memory_kb") or 0.0),
                    )
                )

        self._sync_interview_from_state(interview, new_state)
        self._persist_report_if_complete(db, interview, new_state)
        db.commit()
        db.refresh(interview)

        return SubmitCodeResponse(
            session_id=interview.id,
            interview_phase=interview.interview_phase,
            current_question=str(new_state.get("current_question") or ""),
            current_question_type=new_state.get("current_question_type"),
            current_problem_id=new_state.get("current_problem_id"),
            execution_result=self._public_execution(raw_exec),
            execution_attempts=int(new_state.get("execution_attempts") or 0),
            infra_retries=int(new_state.get("infra_retries") or 0),
            is_complete=interview.is_complete,
        )

    def prepare_answer_stream(
        self,
        db: Session,
        session_id: str,
        payload: RespondRequest,
    ) -> Callable[[], Iterator[str]]:
        """Validate turn & persist submission, returning an SSE stream generator."""
        interview = self._require_interview(db, session_id)
        if interview.is_complete:
            raise InterviewConflictError("Interview is already complete.")

        submission = SubmissionModel(
            interview_id=interview.id,
            turn_number=interview.total_turns,
            answer_text=payload.answer,
            code="",
            language="python",
            problem_id=interview.current_problem_id,
        )
        db.add(submission)
        db.flush()

        return self._build_stream(
            db=db,
            interview=interview,
            submission=submission,
            resume_payload={"answer": payload.answer, "language": "python"},
            track_execution=False,
            prev_history_len=0,
            problem_id=interview.current_problem_id,
        )

    def prepare_code_stream(
        self,
        db: Session,
        session_id: str,
        payload: SubmitCodeRequest,
    ) -> Callable[[], Iterator[str]]:
        """Validate coding turn & persist submission, returning an SSE generator."""
        interview = self._require_interview(db, session_id)
        if interview.is_complete:
            raise InterviewConflictError("Interview is already complete.")

        current_state = self._graph.get_state(thread_id=interview.thread_id) or {}
        q_type = current_state.get("current_question_type")
        phase = current_state.get("interview_phase", interview.interview_phase)
        if phase != InterviewPhase.CODING.value and q_type not in (
            QuestionType.CODING.value,
            QuestionType.FOLLOW_UP.value,
        ):
            raise InterviewConflictError(
                "Current turn does not accept code submissions."
            )

        prev_history_len = len(current_state.get("execution_history") or [])
        problem_id = current_state.get("current_problem_id") or interview.current_problem_id

        submission = SubmissionModel(
            interview_id=interview.id,
            turn_number=interview.total_turns,
            answer_text=payload.answer,
            code=payload.code,
            language=payload.language,
            problem_id=problem_id,
        )
        db.add(submission)
        db.flush()

        return self._build_stream(
            db=db,
            interview=interview,
            submission=submission,
            resume_payload={
                "code": payload.code,
                "language": payload.language,
                "answer": payload.answer,
            },
            track_execution=True,
            prev_history_len=prev_history_len,
            problem_id=problem_id,
        )

    def _build_stream(
        self,
        *,
        db: Session,
        interview: InterviewModel,
        submission: SubmissionModel,
        resume_payload: Mapping[str, Any],
        track_execution: bool,
        prev_history_len: int,
        problem_id: str | None,
    ) -> Callable[[], Iterator[str]]:
        def _iter() -> Iterator[str]:
            try:
                for update in self._graph.stream_resume(
                    payload=resume_payload,
                    thread_id=interview.thread_id,
                ):
                    for node_name, delta in update.items():
                        if not isinstance(delta, Mapping):
                            continue
                        for event_name, event_data in self._events_for_node_update(
                            interview_id=interview.id,
                            node_name=node_name,
                            delta=delta,
                        ):
                            yield format_sse(event_name, event_data)

                new_state = self._graph.get_state(thread_id=interview.thread_id)
                if track_execution:
                    new_history = list(new_state.get("execution_history") or [])
                    raw_exec = new_state.get("execution_result")
                    if len(new_history) > prev_history_len or isinstance(raw_exec, dict):
                        exec_entry = (
                            new_history[-1]
                            if len(new_history) > prev_history_len
                            else raw_exec
                        )
                        if isinstance(exec_entry, dict):
                            db.add(
                                ExecutionModel(
                                    interview_id=interview.id,
                                    submission_id=submission.id,
                                    problem_id=str(problem_id or "unknown"),
                                    status=str(exec_entry.get("status") or "unknown"),
                                    passed_count=int(exec_entry.get("passed_count") or 0),
                                    total_count=int(exec_entry.get("total_count") or 0),
                                    perf_ok=exec_entry.get("perf_ok"),
                                    error=str(exec_entry.get("error") or ""),
                                    cpu_time_ms=float(exec_entry.get("cpu_time_ms") or 0.0),
                                    memory_kb=float(exec_entry.get("memory_kb") or 0.0),
                                )
                            )

                self._sync_interview_from_state(interview, new_state)
                self._persist_report_if_complete(db, interview, new_state)
                db.commit()
                db.refresh(interview)

                state_resp = self._state_response(interview, new_state)
                yield format_sse("state", state_resp.model_dump(mode="json"))
                yield format_sse(
                    "done",
                    {
                        "session_id": interview.id,
                        "is_complete": interview.is_complete,
                    },
                )
            except Exception as exc:
                db.rollback()
                logger.warning(
                    "event=interview_stream_error session_id=%s error=%s",
                    interview.id,
                    type(exc).__name__,
                )
                yield format_sse("error", {"detail": "Stream execution failed."})

        return _iter

    def _events_for_node_update(
        self,
        *,
        interview_id: str,
        node_name: str,
        delta: Mapping[str, Any],
    ) -> list[tuple[str, dict[str, Any]]]:
        """Map LangGraph node updates to whitelisted, sanitized SSE payloads."""
        if node_name == "interviewer":
            question = str(delta.get("current_question") or "")
            if not question:
                return []
            pid = delta.get("current_problem_id")
            prob = self._public_problem(pid)
            return [
                (
                    "question",
                    {
                        "session_id": interview_id,
                        "interview_phase": str(delta.get("interview_phase") or ""),
                        "current_turn": int(delta.get("current_turn") or 0),
                        "total_turns": int(delta.get("total_turns") or 0),
                        "current_question": question,
                        "current_question_type": delta.get("current_question_type"),
                        "current_problem_id": pid,
                        "problem": prob.model_dump(mode="json") if prob else None,
                    },
                )
            ]

        if node_name == "executor":
            summary = self._public_execution(delta.get("execution_result"))
            return [
                (
                    "execution",
                    {
                        "session_id": interview_id,
                        "execution_result": (
                            summary.model_dump(mode="json") if summary else None
                        ),
                        "execution_attempts": int(delta.get("execution_attempts") or 0),
                        "infra_retries": int(delta.get("infra_retries") or 0),
                    },
                )
            ]

        if node_name == "debater":
            return [
                (
                    "follow_up",
                    {
                        "session_id": interview_id,
                        "current_question": str(delta.get("current_question") or ""),
                        "current_question_type": delta.get("current_question_type"),
                        "follow_up_count": int(delta.get("follow_up_count") or 0),
                        "complexity_analysis": str(delta.get("complexity_analysis") or ""),
                    },
                )
            ]

        if node_name == "assessor":
            return [
                (
                    "report_ready",
                    {
                        "session_id": interview_id,
                        "interview_phase": InterviewPhase.COMPLETE.value,
                        "total_score": float(delta.get("total_score") or 0.0),
                        "verdict": str(delta.get("final_verdict") or ""),
                        "is_complete": True,
                    },
                )
            ]

        return []

    def get_report(self, db: Session, session_id: str) -> ReportResponse:
        """Return the finalized assessment report without rubric weights."""
        interview = self._require_interview(db, session_id)
        report = interview.report
        if report is None:
            raise InterviewConflictError("Interview report is not ready yet.")

        return ReportResponse(
            session_id=interview.id,
            company=interview.target_company,
            role=interview.target_role,
            rubric_scores=json.loads(report.rubric_scores_json),
            total_score=report.total_score,
            verdict=report.verdict,
            strengths=json.loads(report.strengths_json),
            weaknesses=json.loads(report.weaknesses_json),
            code_not_scored=report.code_not_scored,
            final_feedback=report.final_feedback,
            created_at=report.created_at,
        )

    # ── Internals ───────────────────────────────────────────────────

    def _require_interview(self, db: Session, session_id: str) -> InterviewModel:
        interview = db.get(InterviewModel, session_id)
        if interview is None:
            raise InterviewNotFoundError(f"Interview '{session_id}' not found.")
        return interview

    def _is_complete(self, state: Mapping[str, Any]) -> bool:
        return state.get("interview_phase") == InterviewPhase.COMPLETE.value

    def _sync_interview_from_state(
        self,
        interview: InterviewModel,
        state: Mapping[str, Any],
    ) -> None:
        interview.interview_phase = str(
            state.get("interview_phase", interview.interview_phase)
        )
        interview.current_turn = int(state.get("current_turn", interview.current_turn) or 0)
        interview.total_turns = int(state.get("total_turns", interview.total_turns) or 0)
        interview.current_problem_id = state.get("current_problem_id")
        interview.is_complete = self._is_complete(state)

    def _persist_report_if_complete(
        self,
        db: Session,
        interview: InterviewModel,
        state: Mapping[str, Any],
    ) -> None:
        if not self._is_complete(state) or interview.report is not None:
            return
        history = state.get("execution_history") or []
        evaluated = [
            item for item in history
            if item.get("status") not in ("infra_error", "not_evaluated")
        ]
        code_not_scored = bool(history) and not evaluated
        db.add(
            ReportModel(
                interview_id=interview.id,
                total_score=float(state.get("total_score") or 0.0),
                verdict=str(state.get("final_verdict") or "no_hire"),
                rubric_scores_json=json.dumps(state.get("rubric_scores") or {}),
                strengths_json=json.dumps(list(state.get("strengths") or [])),
                weaknesses_json=json.dumps(list(state.get("weaknesses") or [])),
                final_feedback=str(state.get("final_feedback") or ""),
                code_not_scored=code_not_scored,
            )
        )

    def _public_problem(self, problem_id: str | None) -> PublicProblemView | None:
        if not problem_id:
            return None
        spec = self._problem_bank.get(problem_id)
        if spec is None:
            return None
        examples = [
            PublicExampleView(args=list(t.args), expected=t.expected)
            for t in getattr(spec, "public_tests", ())
        ]
        return PublicProblemView(
            id=spec.id,
            title=spec.title,
            statement=spec.statement,
            function_name=spec.function_name,
            difficulty=spec.difficulty,
            public_examples=examples,
        )

    def _public_execution(self, raw: Any) -> ExecutionPublicSummary | None:
        if not isinstance(raw, Mapping):
            return None
        return ExecutionPublicSummary(
            status=str(raw.get("status") or "unknown"),
            passed_count=int(raw.get("passed_count") or 0),
            total_count=int(raw.get("total_count") or 0),
            perf_ok=raw.get("perf_ok"),
            error=str(raw.get("error") or ""),
            message=str(raw.get("message") or ""),
            cpu_time_ms=float(raw.get("cpu_time_ms") or 0.0),
            memory_kb=float(raw.get("memory_kb") or 0.0),
        )

    def _state_response(
        self,
        interview: InterviewModel,
        state: Mapping[str, Any],
    ) -> InterviewStateResponse:
        problem_id = state.get("current_problem_id")
        return InterviewStateResponse(
            session_id=interview.id,
            candidate_name=interview.candidate_name,
            target_company=interview.target_company,
            target_role=interview.target_role,
            interview_mode=interview.interview_mode,
            difficulty=interview.difficulty,
            interview_phase=str(state.get("interview_phase", interview.interview_phase)),
            current_turn=int(state.get("current_turn", interview.current_turn) or 0),
            total_turns=int(state.get("total_turns", interview.total_turns) or 0),
            current_question=str(state.get("current_question") or ""),
            current_question_type=state.get("current_question_type"),
            current_problem_id=problem_id,
            problem=self._public_problem(problem_id),
            execution_attempts=int(state.get("execution_attempts") or 0),
            infra_retries=int(state.get("infra_retries") or 0),
            execution_result=self._public_execution(state.get("execution_result")),
            is_complete=self._is_complete(state),
        )

    def _state_from_model(self, interview: InterviewModel) -> dict[str, Any]:
        return {
            "interview_phase": interview.interview_phase,
            "current_turn": interview.current_turn,
            "total_turns": interview.total_turns,
            "current_problem_id": interview.current_problem_id,
            "current_question": "",
            "current_question_type": None,
        }

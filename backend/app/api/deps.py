# filepath: backend/app/api/deps.py
"""
PlaceMate — FastAPI Dependencies & Graph Wiring (Step 8.3)
===========================================================

Wires SQLAlchemy sessions, the compiled LangGraph checkpointer runner, and
``InterviewService``.  Provides test overrides for clean isolated integration
tests.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator, Mapping

from langgraph.types import Command

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.graph.state import make_initial_state
from app.graph.workflow import build_interview_graph
from app.services.interview_service import InterviewGraphRunner, InterviewService

_BACKEND_ROOT: Path = Path(__file__).resolve().parents[2]


class LangGraphRunner:
    """Adapts a compiled LangGraph to ``InterviewGraphRunner``."""

    def __init__(self, compiled_graph: Any) -> None:
        self._graph = compiled_graph

    def start(
        self,
        *,
        initial_params: Mapping[str, Any],
        thread_id: str,
    ) -> dict[str, Any]:
        state = make_initial_state(**initial_params)
        config = {"configurable": {"thread_id": thread_id}}
        self._graph.invoke(state, config)
        return self.get_state(thread_id=thread_id)

    def resume(
        self,
        *,
        payload: Mapping[str, Any],
        thread_id: str,
    ) -> dict[str, Any]:
        config = {"configurable": {"thread_id": thread_id}}
        self._graph.invoke(Command(resume=dict(payload)), config)
        return self.get_state(thread_id=thread_id)

    def stream_resume(
        self,
        *,
        payload: Mapping[str, Any],
        thread_id: str,
    ) -> Iterator[dict[str, Any]]:
        config = {"configurable": {"thread_id": thread_id}}
        return self._graph.stream(
            Command(resume=dict(payload)),
            config,
            stream_mode="updates",
        )

    def get_state(self, *, thread_id: str) -> dict[str, Any]:
        config = {"configurable": {"thread_id": thread_id}}
        snap = self._graph.get_state(config)
        return dict(snap.values) if snap and snap.values else {}


_cached_runner: InterviewGraphRunner | None = None
_runner_override: InterviewGraphRunner | None = None


def get_graph_runner(settings: Settings | None = None) -> InterviewGraphRunner:
    """Return the cached graph runner built from application settings."""
    global _cached_runner
    if _runner_override is not None:
        return _runner_override
    if _cached_runner is None:
        cfg = settings or get_settings()
        sqlite_path: Path | None = None
        if cfg.checkpointer_backend == "sqlite":
            sqlite_path = _BACKEND_ROOT / "data" / "checkpoints.sqlite"
        compiled = build_interview_graph(
            checkpointer_backend=cfg.checkpointer_backend,
            sqlite_path=sqlite_path,
        )
        _cached_runner = LangGraphRunner(compiled)
    return _cached_runner


def set_graph_runner(runner: InterviewGraphRunner | None) -> None:
    """Test seam: override the graph runner used by API routes."""
    global _runner_override, _cached_runner
    _runner_override = runner
    if runner is None:
        _cached_runner = None


def reset_api_state() -> None:
    """Reset cached API runner (test isolation)."""
    global _runner_override, _cached_runner
    _runner_override = None
    _cached_runner = None


def get_interview_service() -> InterviewService:
    """FastAPI dependency returning an ``InterviewService`` instance."""
    return InterviewService(graph_runner=get_graph_runner())


__all__ = [
    "LangGraphRunner",
    "get_db",
    "get_graph_runner",
    "get_interview_service",
    "reset_api_state",
    "set_graph_runner",
]

# filepath: backend/tests/conftest.py
"""Shared pytest fixtures."""

from __future__ import annotations

import os

import pytest

from app.graph.state import make_initial_state
from app.graph.workflow import build_interview_graph


@pytest.fixture(autouse=True)
def _isolate_provider_env(
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> None:
    """Keep the developer's shell env from leaking into offline tests."""
    if request.node.get_closest_marker("live") is not None:
        return
    for key in list(os.environ):
        if key.startswith(("LLM_", "JUDGE0_")) or key in (
            "QUESTION_SOURCE",
            "SANDBOX_PROVIDER",
        ):
            monkeypatch.delenv(key, raising=False)


@pytest.fixture
def initial_state():
    """A fresh, fully-populated interview state."""
    return make_initial_state(
        session_id="test",
        candidate_name="Test Candidate",
        target_company="Amazon",
        target_role="SDE",
    )


@pytest.fixture
def sqlite_path(tmp_path):
    """An isolated checkpoint DB so tests never touch data/checkpoints.sqlite."""
    return tmp_path / "checkpoints.sqlite"


@pytest.fixture
def make_graph(sqlite_path):
    """Factory: every call returns a NEW compiled graph on the SAME sqlite file
    (simulates restarting the server)."""

    def _make():
        return build_interview_graph("sqlite", sqlite_path=sqlite_path)

    return _make

# filepath: backend/tests/integration/test_rag.py
"""
Phase 5 integration tests: ingest curated knowledge -> retrieve -> prompt ->
QuestionService -> LangGraph workflow (100% offline with FakeLLM).
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterator
import uuid

import pytest
from langgraph.types import Command

from app.core.config import Settings
from app.core.enums import Difficulty, InterviewMode, InterviewPhase, QuestionType
from app.graph.state import make_initial_state
from app.graph.workflow import build_interview_graph
from app.rag.embeddings import LocalEmbeddings
from app.rag.ingest import ingest_directory
from app.rag.retriever import RagRetriever, reset_retriever, set_retriever
from app.rag.vector_store import SQLiteVectorStore
from app.services import problem_bank
from app.services.interviewer_prompts import PROMPT_TOKEN_BUDGET, estimate_tokens
from app.services.question_service import (
    FallbackQuestion,
    QuestionRequest,
    QuestionService,
    reset_question_service,
    set_question_service,
)
from app.tools.fake_llm import FakeLLM

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "data" / "knowledge"


@pytest.fixture(autouse=True)
def _clean_seams() -> Iterator[None]:
    reset_retriever()
    reset_question_service()
    try:
        yield
    finally:
        reset_retriever()
        reset_question_service()


def test_real_knowledge_corpus_ingests_and_injects_context_into_prompt(
    tmp_path: Path,
) -> None:
    embedder = LocalEmbeddings()
    with SQLiteVectorStore(tmp_path / "rag.sqlite") as store:
        summary = ingest_directory(KNOWLEDGE_DIR, store=store, embedder=embedder)
        assert summary.documents_loaded >= 4
        assert summary.chunks_upserted >= 4

        retriever = RagRetriever(store=store, embedder=embedder, default_top_k=3)
        fake = FakeLLM(
            responses=[
                {
                    "question": "How would you design idempotent retries with backpressure?",
                    "question_type": "technical",
                    "topic": "reliability",
                    "difficulty": "medium",
                    "problem_id": None,
                }
            ]
        )
        svc = QuestionService(
            llm=fake,
            settings=Settings(
                _env_file=None,
                question_source="llm",
                rag_enabled=True,
                rag_top_k=3,
            ),
            problem_bank=problem_bank,
            retriever=retriever,
        )

        result = svc.get_question(
            QuestionRequest(
                phase=InterviewPhase.TECHNICAL,
                mode=InterviewMode.STANDARD,
                company="ExampleCorp",
                role="Backend Engineer",
                difficulty=Difficulty.MEDIUM,
                candidate_name="Ada",
                current_turn=0,
                expected_question_type=QuestionType.TECHNICAL,
                fallback=FallbackQuestion("Fallback?", QuestionType.TECHNICAL),
                covered_topics=["reliability", "backpressure"],
            )
        )

        assert result.source == "llm"
        call = fake.calls[0]
        assert "<retrieved_context>" in call.user_prompt
        assert "ExampleCorp" in call.user_prompt
        assert "backpressure" in call.user_prompt.lower()
        assert (
            estimate_tokens(call.system_prompt) + estimate_tokens(call.user_prompt)
            <= PROMPT_TOKEN_BUDGET
        )
        lowered = f"{call.system_prompt}\n{call.user_prompt}".lower()
        assert "hidden_tests" not in lowered
        assert "rubric_weights" not in lowered


def test_graph_interviewer_receives_rag_context_via_service_seam(
    tmp_path: Path,
) -> None:
    embedder = LocalEmbeddings()
    with SQLiteVectorStore(tmp_path / "graph_rag.sqlite") as store:
        ingest_directory(KNOWLEDGE_DIR, store=store, embedder=embedder)
        retriever = RagRetriever(store=store, embedder=embedder, default_top_k=2)
        set_retriever(retriever)

        fake = FakeLLM(
            responses=[
                {
                    "question": "Tell me about an incident you owned end-to-end.",
                    "question_type": "behavioral",
                    "topic": "ownership",
                    "difficulty": "medium",
                    "problem_id": None,
                },
                {
                    "question": "How do B-Tree indexes trade off read and write speed?",
                    "question_type": "technical",
                    "topic": "databases",
                    "difficulty": "medium",
                    "problem_id": None,
                },
            ]
        )
        set_question_service(
            QuestionService(
                llm=fake,
                settings=Settings(
                    _env_file=None,
                    question_source="llm",
                    rag_enabled=True,
                    rag_top_k=2,
                ),
                problem_bank=problem_bank,
            )
        )

        graph = build_interview_graph(checkpointer_backend="memory")
        config = {"configurable": {"thread_id": f"rag-{uuid.uuid4().hex}"}}
        graph.invoke(
            make_initial_state(
                session_id="rag-wf",
                candidate_name="Ada",
                target_company="ExampleCorp",
                target_role="Backend Engineer",
                interview_mode=InterviewMode.QUICK_FIRE.value,
            ),
            config,
        )
        assert "<retrieved_context>" in fake.calls[0].user_prompt

        graph.invoke(
            Command(resume={"answer": "I led the postmortem and fixed the queue."}),
            config,
        )
        assert len(fake.calls) == 2
        assert "<retrieved_context>" in fake.calls[1].user_prompt

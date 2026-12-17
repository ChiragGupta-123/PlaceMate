# filepath: backend/app/rag/retriever.py
"""
PlaceMate — RAG Retriever & Test Seam (Step 5.3)
================================================

Retrieves curated interview-context snippets for ``QuestionService`` based on
deterministic interview state (phase, company, role, difficulty, covered topics).
Never embeds raw untrusted candidate text and always fails open to ``[]``.
"""

from __future__ import annotations

import logging
from pathlib import Path
import re
from typing import Protocol, Sequence, runtime_checkable

from app.core.config import Settings, get_settings
from app.rag.embeddings import EmbeddingInterface, LocalEmbeddings
from app.rag.ingest import ingest_directory
from app.rag.metadata import RetrievedChunk, contains_forbidden_knowledge
from app.rag.vector_store import SQLiteVectorStore, VectorStoreInterface

logger = logging.getLogger(__name__)

_MAX_SNIPPETS: int = 5
_TAG_ESCAPE_RE = re.compile(
    r"</?(?:candidate_answer|recent_turns|covered_topics|rolling_summary"
    r"|retrieved_context|interview_state)\s*>",
    re.IGNORECASE,
)


def _escape_structural_tags(text: str) -> str:
    return _TAG_ESCAPE_RE.sub(
        lambda m: m.group(0).replace("<", "&lt;").replace(">", "&gt;"),
        text,
    )


def _enum_str(value: object) -> str:
    val = getattr(value, "value", value)
    return str(val).strip().lower()


@runtime_checkable
class RetrieverInterface(Protocol):
    """Contract used by ``QuestionService`` to fetch interview context."""

    def retrieve_for_interview(
        self,
        *,
        phase: object,
        company: str = "",
        role: str = "",
        difficulty: object = "",
        covered_topics: Sequence[str] = (),
        top_k: int | None = None,
    ) -> list[str]: ...


class RagRetriever:
    """Metadata-aware vector retriever over ``VectorStoreInterface``."""

    def __init__(
        self,
        *,
        store: VectorStoreInterface,
        embedder: EmbeddingInterface,
        default_top_k: int = 3,
        min_score: float = 0.0,
    ) -> None:
        self._store = store
        self._embedder = embedder
        self._default_top_k = max(1, int(default_top_k))
        self._min_score = float(min_score)

    def retrieve(
        self,
        query: str,
        *,
        company: str = "",
        role: str = "",
        phase: str = "",
        difficulty: str = "",
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        """Return up to *top_k* eligible chunks ranked by relevance + metadata match."""
        k = self._default_top_k if top_k is None else int(top_k)
        if k <= 0 or not query.strip() or self._store.count() == 0:
            return []

        query_vec = self._embedder.embed_query(query)
        candidates = self._store.search(
            query_vec,
            top_k=max(self._store.count(), k),
        )

        req_company = company.strip().lower()
        req_role = role.strip().lower()
        req_phase = phase.strip().lower()
        req_diff = difficulty.strip().lower()

        ranked: list[tuple[float, str, RetrievedChunk]] = []
        for item in candidates:
            meta = item.chunk.metadata
            if meta.company and req_company and meta.company != req_company:
                continue
            if meta.company and not req_company:
                continue
            if meta.role and req_role and meta.role != req_role:
                continue
            if meta.phase and req_phase and meta.phase != req_phase:
                continue
            if meta.difficulty and req_diff and meta.difficulty != req_diff:
                continue
            if item.score < self._min_score:
                continue
            if contains_forbidden_knowledge(item.chunk.text):
                continue

            bonus = 0.0
            if req_company and meta.company == req_company:
                bonus += 0.05
            if req_role and meta.role == req_role:
                bonus += 0.05
            if req_phase and meta.phase == req_phase:
                bonus += 0.05

            ranked.append((item.score + bonus, item.chunk.chunk_id, item))

        ranked.sort(key=lambda entry: (-entry[0], entry[1]))
        return [entry[2] for entry in ranked[:k]]

    def retrieve_for_interview(
        self,
        *,
        phase: object,
        company: str = "",
        role: str = "",
        difficulty: object = "",
        covered_topics: Sequence[str] = (),
        top_k: int | None = None,
    ) -> list[str]:
        """Build a state query and return sanitized context snippets."""
        phase_str = _enum_str(phase)
        diff_str = _enum_str(difficulty)
        company_str = company.strip().lower()
        role_str = role.strip().lower()
        topics_text = " ".join(
            str(t).strip().lower() for t in covered_topics if str(t).strip()
        )
        query = " ".join(
            part
            for part in (phase_str, company_str, role_str, diff_str, topics_text)
            if part
        )

        k = min(_MAX_SNIPPETS, self._default_top_k if top_k is None else int(top_k))
        hits = self.retrieve(
            query,
            company=company,
            role=role,
            phase=phase_str,
            difficulty=diff_str,
            top_k=k,
        )

        snippets: list[str] = []
        seen: set[str] = set()
        for hit in hits:
            label = hit.chunk.metadata.heading or hit.chunk.metadata.title
            body = " ".join(hit.chunk.text.split())
            raw = f"[{label}] {body}" if label else body
            clean = _escape_structural_tags(raw)
            if clean and clean not in seen:
                seen.add(clean)
                snippets.append(clean)
        return snippets[:k]


# ── Singleton / test seam ────────────────────────────────────────────

_cached_retriever: RagRetriever | None = None
_retriever_override: RetrieverInterface | None = None
_BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _resolve_backend_path(configured: str) -> Path:
    path = Path(configured)
    return path if path.is_absolute() else (_BACKEND_ROOT / path)


def get_retriever(settings: Settings | None = None) -> RetrieverInterface | None:
    """Return the active retriever, or ``None`` when ``rag_enabled`` is False."""
    global _cached_retriever
    if _retriever_override is not None:
        return _retriever_override

    cfg = settings or get_settings()
    if not cfg.rag_enabled:
        return None

    if _cached_retriever is None:
        db_path = _resolve_backend_path(cfg.rag_db_path)
        knowledge_dir = _resolve_backend_path(cfg.rag_knowledge_dir)
        store = SQLiteVectorStore(db_path)
        embedder = LocalEmbeddings()
        if store.count() == 0 and knowledge_dir.is_dir():
            ingest_directory(knowledge_dir, store=store, embedder=embedder)
        _cached_retriever = RagRetriever(
            store=store,
            embedder=embedder,
            default_top_k=cfg.rag_top_k,
        )
        logger.info(
            "event=rag_retriever_ready chunks=%d top_k=%d",
            store.count(),
            cfg.rag_top_k,
        )
    return _cached_retriever


def set_retriever(retriever: RetrieverInterface | None) -> None:
    """Test seam: override the retriever returned by ``get_retriever``."""
    global _retriever_override, _cached_retriever
    _retriever_override = retriever
    if retriever is None:
        _cached_retriever = None


def reset_retriever() -> None:
    """Clear both override and cached default retriever (test isolation)."""
    global _retriever_override, _cached_retriever
    _retriever_override = None
    _cached_retriever = None

# filepath: backend/app/rag/vector_store.py
"""
PlaceMate — SQLite Vector Store (Step 5.2)
==========================================

Zero-dependency persistent vector store backed by ``sqlite3``.
Supports idempotent upserts, exact metadata filtering, and deterministic
cosine similarity ranking.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sqlite3
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

from app.rag.metadata import ChunkMetadata, DocumentChunk, RetrievedChunk

_ALLOWED_FILTER_COLUMNS: frozenset[str] = frozenset(
    {"doc_id", "company", "role", "phase", "topic", "difficulty"}
)


@runtime_checkable
class VectorStoreInterface(Protocol):
    """Contract for vector store backends."""

    def upsert(
        self,
        chunks: Sequence[DocumentChunk],
        embeddings: Sequence[Sequence[float]],
    ) -> int: ...

    def search(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int = 5,
        filters: Mapping[str, str] | None = None,
    ) -> list[RetrievedChunk]: ...

    def count(self) -> int: ...


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if len(a) != len(b):
        raise ValueError(
            f"vector dimension mismatch: expected {len(a)}, got {len(b)}"
        )
    if not a:
        raise ValueError("vectors must be non-empty")

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for va, vb in zip(a, b):
        dot += va * vb
        norm_a += va * va
        norm_b += vb * vb
    denom = math.sqrt(norm_a) * math.sqrt(norm_b)
    if denom == 0.0:
        return 0.0
    return dot / denom


class SQLiteVectorStore:
    """Persistent or in-memory SQLite-backed vector store."""

    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self._is_memory = str(db_path) == ":memory:"
        if not self._is_memory:
            path = Path(db_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            target = str(path)
        else:
            target = ":memory:"

        self._conn = sqlite3.connect(target, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def __enter__(self) -> "SQLiteVectorStore":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS rag_chunks (
                    chunk_id   TEXT PRIMARY KEY,
                    doc_id     TEXT NOT NULL,
                    chunk_idx  INTEGER NOT NULL,
                    text       TEXT NOT NULL,
                    source     TEXT NOT NULL,
                    title      TEXT NOT NULL,
                    company    TEXT NOT NULL,
                    role       TEXT NOT NULL,
                    phase      TEXT NOT NULL,
                    topic      TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    heading    TEXT NOT NULL,
                    embedding  TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_rag_chunks_filters
                ON rag_chunks (company, role, phase)
                """
            )

    def upsert(
        self,
        chunks: Sequence[DocumentChunk],
        embeddings: Sequence[Sequence[float]],
    ) -> int:
        """Insert or update chunks with their embeddings idempotently."""
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"chunks ({len(chunks)}) and embeddings ({len(embeddings)}) length mismatch"
            )
        if not chunks:
            return 0

        expected_dim = len(embeddings[0])
        if expected_dim == 0:
            raise ValueError("embeddings must be non-empty")
        for vec in embeddings:
            if len(vec) != expected_dim:
                raise ValueError("all embeddings in a batch must have the same dimension")

        rows = [
            (
                chunk.chunk_id,
                chunk.metadata.doc_id,
                chunk.index,
                chunk.text,
                chunk.metadata.source,
                chunk.metadata.title,
                chunk.metadata.company.lower(),
                chunk.metadata.role.lower(),
                chunk.metadata.phase.lower(),
                chunk.metadata.topic.lower(),
                chunk.metadata.difficulty.lower(),
                chunk.metadata.heading,
                json.dumps([float(v) for v in vec]),
            )
            for chunk, vec in zip(chunks, embeddings)
        ]

        with self._conn:
            self._conn.executemany(
                """
                INSERT INTO rag_chunks (
                    chunk_id, doc_id, chunk_idx, text, source, title,
                    company, role, phase, topic, difficulty, heading, embedding
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(chunk_id) DO UPDATE SET
                    doc_id     = excluded.doc_id,
                    chunk_idx  = excluded.chunk_idx,
                    text       = excluded.text,
                    source     = excluded.source,
                    title      = excluded.title,
                    company    = excluded.company,
                    role       = excluded.role,
                    phase      = excluded.phase,
                    topic      = excluded.topic,
                    difficulty = excluded.difficulty,
                    heading    = excluded.heading,
                    embedding  = excluded.embedding
                """,
                rows,
            )
        return len(rows)

    def search(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int = 5,
        filters: Mapping[str, str] | None = None,
    ) -> list[RetrievedChunk]:
        """Return up to *top_k* chunks ranked by cosine similarity."""
        if not query_embedding:
            raise ValueError("query_embedding must be non-empty")
        if top_k <= 0:
            return []

        clauses: list[str] = []
        params: list[str] = []
        if filters:
            for key, value in filters.items():
                if key not in _ALLOWED_FILTER_COLUMNS:
                    raise ValueError(f"unsupported metadata filter: {key!r}")
                clean = value.strip().lower()
                if clean:
                    clauses.append(f"{key} = ?")
                    params.append(clean)

        sql = "SELECT * FROM rag_chunks"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)

        rows = self._conn.execute(sql, params).fetchall()
        scored: list[RetrievedChunk] = []
        for row in rows:
            vec = json.loads(row["embedding"])
            score = cosine_similarity(query_embedding, vec)
            chunk = DocumentChunk(
                chunk_id=row["chunk_id"],
                index=int(row["chunk_idx"]),
                text=row["text"],
                metadata=ChunkMetadata(
                    doc_id=row["doc_id"],
                    source=row["source"],
                    title=row["title"],
                    company=row["company"],
                    role=row["role"],
                    phase=row["phase"],
                    topic=row["topic"],
                    difficulty=row["difficulty"],
                    heading=row["heading"],
                ),
            )
            scored.append(RetrievedChunk(chunk=chunk, score=score))

        scored.sort(key=lambda item: (-item.score, item.chunk.chunk_id))
        return scored[:top_k]

    def count(self) -> int:
        """Return total number of stored chunks."""
        row = self._conn.execute("SELECT COUNT(*) AS cnt FROM rag_chunks").fetchone()
        return int(row["cnt"]) if row is not None else 0

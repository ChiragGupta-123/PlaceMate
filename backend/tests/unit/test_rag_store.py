# filepath: backend/tests/unit/test_rag_store.py
"""
Step 5.2 tests: offline embeddings, SQLiteVectorStore, and ingestion.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from app.rag.embeddings import EmbeddingInterface, FakeEmbeddings, LocalEmbeddings
from app.rag.ingest import IngestSummary, ingest_directory
from app.rag.metadata import ChunkMetadata, DocumentChunk
from app.rag.vector_store import (
    SQLiteVectorStore,
    VectorStoreInterface,
    cosine_similarity,
)


def _chunk(
    chunk_id: str,
    text: str,
    *,
    doc_id: str = "doc1",
    index: int = 0,
    company: str = "",
    role: str = "",
    phase: str = "technical",
    topic: str = "",
) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        index=index,
        text=text,
        metadata=ChunkMetadata(
            doc_id=doc_id,
            source=f"{doc_id}.md",
            company=company,
            role=role,
            phase=phase,
            topic=topic,
        ),
    )


# ── Embeddings ───────────────────────────────────────────────────────

def test_local_embeddings_protocol_determinism_and_similarity() -> None:
    embedder = LocalEmbeddings(dimension=128)
    assert isinstance(embedder, EmbeddingInterface)
    assert embedder.dimension == 128

    v1 = embedder.embed_query("consistent hashing distributed cache")
    v2 = embedder.embed_query("consistent hashing distributed cache")
    assert v1 == v2
    assert len(v1) == 128
    assert math.isclose(math.sqrt(sum(x * x for x in v1)), 1.0, rel_tol=1e-6)

    empty = embedder.embed_query("   ")
    assert empty == [0.0] * 128

    doc_vecs = embedder.embed_documents([
        "Consistent hashing minimizes key remapping in a distributed cache.",
        "Tell me about a time you resolved a conflict with a teammate.",
    ])
    sim_relevant = cosine_similarity(v1, doc_vecs[0])
    sim_unrelated = cosine_similarity(v1, doc_vecs[1])
    assert sim_relevant > sim_unrelated


def test_fake_embeddings_mapping_and_validation() -> None:
    fake = FakeEmbeddings({"q": [1.0, 0.0, 0.0, 0.0]}, dimension=4)
    assert isinstance(fake, EmbeddingInterface)
    assert fake.embed_query("q") == [1.0, 0.0, 0.0, 0.0]

    with pytest.raises(ValueError):
        FakeEmbeddings({"bad": [1.0, 2.0]}, dimension=4)


# ── Vector store ─────────────────────────────────────────────────────

def test_sqlite_vector_store_upsert_search_filter_and_persistence(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "rag.sqlite"
    embedder = FakeEmbeddings(
        {
            "alpha": [1.0, 0.0, 0.0, 0.0],
            "beta": [0.8, 0.6, 0.0, 0.0],
            "gamma": [0.0, 1.0, 0.0, 0.0],
        },
        dimension=4,
    )
    chunks = [
        _chunk("c1", "alpha", company="acme", role="backend", phase="technical"),
        _chunk("c2", "beta", company="acme", role="frontend", phase="technical"),
        _chunk("c3", "gamma", company="globex", role="backend", phase="coding"),
    ]
    vecs = embedder.embed_documents([c.text for c in chunks])

    with SQLiteVectorStore(db_path) as store:
        assert isinstance(store, VectorStoreInterface)
        assert store.upsert(chunks, vecs) == 3
        assert store.count() == 3

        # Re-upserting the same chunk_ids updates in place without duplicating rows.
        updated = _chunk(
            "c1", "alpha updated", company="acme", role="backend", phase="technical"
        )
        assert store.upsert([updated], [[1.0, 0.0, 0.0, 0.0]]) == 1
        assert store.count() == 3

        results = store.search([1.0, 0.0, 0.0, 0.0], top_k=2)
        assert [r.chunk.chunk_id for r in results] == ["c1", "c2"]
        assert results[0].chunk.text == "alpha updated"
        assert results[0].score > results[1].score

        filtered = store.search(
            [1.0, 0.0, 0.0, 0.0],
            top_k=5,
            filters={"company": "ACME", "role": "backend"},
        )
        assert [r.chunk.chunk_id for r in filtered] == ["c1"]

        assert store.search([1.0, 0.0, 0.0, 0.0], top_k=0) == []
        with pytest.raises(ValueError, match="unsupported metadata filter"):
            store.search([1.0, 0.0, 0.0, 0.0], filters={"unknown": "x"})

    # Persistence check: reopening the same SQLite file retains all rows.
    with SQLiteVectorStore(db_path) as reopened:
        assert reopened.count() == 3
        results = reopened.search([0.0, 1.0, 0.0, 0.0], top_k=1)
        assert results[0].chunk.chunk_id == "c3"


def test_sqlite_vector_store_rejects_mismatched_inputs() -> None:
    with SQLiteVectorStore(":memory:") as store:
        c = _chunk("c1", "hello")
        with pytest.raises(ValueError, match="length mismatch"):
            store.upsert([c], [])
        with pytest.raises(ValueError, match="non-empty"):
            store.upsert([c], [[]])


# ── Ingestion pipeline ───────────────────────────────────────────────

def test_ingest_directory_is_idempotent(tmp_path: Path) -> None:
    knowledge_dir = tmp_path / "knowledge"
    knowledge_dir.mkdir()
    (knowledge_dir / "databases.md").write_text(
        "---\n"
        "title: Database Indexing\n"
        "phase: technical\n"
        "topic: databases\n"
        "---\n\n"
        "# B-Tree Indexes\n"
        "B-Trees accelerate range scans and equality lookups at the cost of write amplification.\n",
        encoding="utf-8",
    )
    (knowledge_dir / "behavioral.md").write_text(
        "---\n"
        "title: Behavioral Prompts\n"
        "phase: intro\n"
        "---\n\n"
        "Ask about ownership, debugging incidents, and technical trade-offs.\n",
        encoding="utf-8",
    )

    embedder = LocalEmbeddings()
    with SQLiteVectorStore(tmp_path / "index.sqlite") as store:
        first = ingest_directory(knowledge_dir, store=store, embedder=embedder)
        assert isinstance(first, IngestSummary)
        assert first.documents_loaded == 2
        assert first.chunks_upserted >= 2
        assert first.total_chunks_in_store == first.chunks_upserted

        # Second run over unchanged files must not create duplicate chunks.
        second = ingest_directory(knowledge_dir, store=store, embedder=embedder)
        assert second.total_chunks_in_store == first.total_chunks_in_store

        hits = store.search(
            embedder.embed_query("How do B-Tree indexes work in databases?"),
            top_k=1,
            filters={"phase": "technical"},
        )
        assert len(hits) == 1
        assert hits[0].chunk.metadata.topic == "databases"

        # Missing directory fails open cleanly.
        empty = ingest_directory(
            tmp_path / "missing_dir", store=store, embedder=embedder
        )
        assert empty.documents_loaded == 0
        assert empty.chunks_upserted == 0

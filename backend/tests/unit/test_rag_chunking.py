# filepath: backend/tests/unit/test_rag_chunking.py
"""
Step 5.1 tests: RAG metadata schemas, safe file loaders, and chunking.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.rag.chunking import chunk_document, chunk_text
from app.rag.loaders import RagLoadError, load_knowledge_dir, load_knowledge_file
from app.rag.metadata import (
    ChunkMetadata,
    DocumentChunk,
    RawDocument,
    contains_forbidden_knowledge,
)


# ── Metadata schemas ─────────────────────────────────────────────────

def test_metadata_forbids_extra_fields_and_traversal_sources() -> None:
    with pytest.raises(ValidationError):
        ChunkMetadata(doc_id="d1", source="topic.md", extra_field="bad")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        ChunkMetadata(doc_id="d1", source="../escape.md")

    with pytest.raises(ValidationError):
        ChunkMetadata(doc_id="d1", source="/abs/path.md")


def test_forbidden_knowledge_detector_catches_hidden_tests_and_keys() -> None:
    assert contains_forbidden_knowledge("Do not leak hidden_tests here")
    assert contains_forbidden_knowledge("perf_test budget = 500ms")
    assert contains_forbidden_knowledge("rubric_weights: 25%")
    assert contains_forbidden_knowledge("AIzaSyDummyKeyValue123456")
    assert not contains_forbidden_knowledge("Explain hash table collision strategies.")


# ── File loaders ─────────────────────────────────────────────────────

def test_load_knowledge_file_parses_frontmatter_and_normalizes_fields(
    tmp_path: Path,
) -> None:
    sub = tmp_path / "backend"
    sub.mkdir()
    doc_path = sub / "caching.md"
    doc_path.write_text(
        "---\n"
        "title: Caching Patterns\n"
        "company: Acme\n"
        "role: Backend Engineer\n"
        "phase: TECHNICAL\n"
        "topic: Caching\n"
        "difficulty: Medium\n"
        "---\n\n"
        "# Write-Through Cache\n"
        "Updates cache and database synchronously.\n",
        encoding="utf-8",
    )

    doc = load_knowledge_file(doc_path, root=tmp_path)

    assert doc.doc_id == "backend__caching"
    assert doc.metadata.source == "backend/caching.md"
    assert doc.metadata.title == "Caching Patterns"
    assert doc.metadata.company == "acme"
    assert doc.metadata.role == "backend engineer"
    assert doc.metadata.phase == "technical"
    assert doc.metadata.topic == "caching"
    assert doc.metadata.difficulty == "medium"
    assert "Write-Through Cache" in doc.content


def test_load_knowledge_file_rejects_outside_root_bad_ext_and_forbidden(
    tmp_path: Path,
) -> None:
    root = tmp_path / "knowledge"
    root.mkdir()
    outside = tmp_path / "outside.md"
    outside.write_text("hello", encoding="utf-8")

    with pytest.raises(RagLoadError, match="escapes"):
        load_knowledge_file(outside, root=root)

    bad_ext = root / "problem.json"
    bad_ext.write_text('{"id": "two_sum"}', encoding="utf-8")
    with pytest.raises(RagLoadError, match="extension"):
        load_knowledge_file(bad_ext, root=root)

    forbidden = root / "leak.md"
    forbidden.write_text("Here are hidden_tests for two_sum.", encoding="utf-8")
    with pytest.raises(RagLoadError, match="forbidden"):
        load_knowledge_file(forbidden, root=root)

    empty_doc = root / "empty.md"
    empty_doc.write_text("---\ntitle: Empty\n---\n   \n", encoding="utf-8")
    with pytest.raises(RagLoadError, match="empty"):
        load_knowledge_file(empty_doc, root=root)


def test_load_knowledge_dir_returns_sorted_docs_or_empty_when_missing(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "does_not_exist"
    assert load_knowledge_dir(missing) == []

    (tmp_path / "b.txt").write_text("Second doc.", encoding="utf-8")
    (tmp_path / "a.md").write_text("First doc.", encoding="utf-8")
    (tmp_path / "ignored.json").write_text("{}", encoding="utf-8")

    docs = load_knowledge_dir(tmp_path)
    assert [d.doc_id for d in docs] == ["a", "b"]


# ── Chunker ──────────────────────────────────────────────────────────

def test_chunk_text_bounds_and_validation() -> None:
    assert chunk_text("   \n\n  ") == []

    with pytest.raises(ValueError):
        chunk_text("abc", chunk_size=0)
    with pytest.raises(ValueError):
        chunk_text("abc", chunk_size=50, chunk_overlap=50)

    long_para = " ".join(f"word{i}" for i in range(80))
    pieces = chunk_text(long_para, chunk_size=120, chunk_overlap=20)
    assert len(pieces) > 1
    assert all(1 <= len(p) <= 120 for p in pieces)
    assert "word0" in pieces[0]
    assert "word79" in pieces[-1]


def test_chunk_document_preserves_headings_and_deterministic_ids() -> None:
    doc = RawDocument(
        doc_id="dsa__arrays",
        content=(
            "# Sliding Window\n"
            "Use two pointers when subarray conditions are monotonic.\n\n"
            "## Hash Maps\n"
            "Trade O(n) space for O(1) average lookup time."
        ),
        metadata=ChunkMetadata(
            doc_id="dsa__arrays",
            source="dsa/arrays.md",
            phase="coding",
            topic="arrays",
        ),
    )

    chunks_a = chunk_document(doc, chunk_size=200, chunk_overlap=20)
    chunks_b = chunk_document(doc, chunk_size=200, chunk_overlap=20)

    assert chunks_a == chunks_b
    assert len(chunks_a) == 2
    assert all(isinstance(c, DocumentChunk) for c in chunks_a)
    assert [c.chunk_id for c in chunks_a] == ["dsa__arrays#0", "dsa__arrays#1"]
    assert chunks_a[0].metadata.heading == "Sliding Window"
    assert chunks_a[1].metadata.heading == "Hash Maps"

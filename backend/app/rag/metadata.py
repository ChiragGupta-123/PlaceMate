# filepath: backend/app/rag/metadata.py
"""
PlaceMate — RAG Metadata & Document Schemas (Step 5.1)
======================================================

Typed contracts for curated interview-knowledge documents and chunks.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Patterns that must NEVER enter the RAG corpus (defense-in-depth against
# accidentally indexing problem-bank hidden tests, rubric weights, or keys).
_FORBIDDEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bhidden_tests\b", re.IGNORECASE),
    re.compile(r"\bperf_test\b", re.IGNORECASE),
    re.compile(r"\brubric_weights?\b", re.IGNORECASE),
    re.compile(r"\b(?:JUDGE0|LLM)_(?:[A-Z0-9_]+_)?KEY\b"),
    re.compile(r"AIzaSy[A-Za-z0-9_-]{10,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}"),
)


def contains_forbidden_knowledge(text: str) -> bool:
    """Return True if *text* contains hidden-test, rubric, or secret markers."""
    return any(pattern.search(text) for pattern in _FORBIDDEN_PATTERNS)


class ChunkMetadata(BaseModel):
    """Structured metadata attached to every document and chunk."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    doc_id: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=300)
    title: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=120)
    role: str = Field(default="", max_length=120)
    phase: str = Field(default="", max_length=60)
    topic: str = Field(default="", max_length=120)
    difficulty: str = Field(default="", max_length=40)
    heading: str = Field(default="", max_length=200)

    @field_validator("source")
    @classmethod
    def _validate_relative_source(cls, value: str) -> str:
        normalized = value.replace("\\", "/").strip()
        if not normalized or normalized.startswith("/") or ".." in normalized.split("/"):
            raise ValueError("source must be a safe relative path")
        return normalized


class RawDocument(BaseModel):
    """A validated source document loaded from the curated knowledge directory."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    doc_id: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    metadata: ChunkMetadata


class DocumentChunk(BaseModel):
    """One chunk ready for embedding and vector-store insertion."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk_id: str = Field(min_length=1, max_length=240)
    index: int = Field(ge=0)
    text: str = Field(min_length=1)
    metadata: ChunkMetadata


class RetrievedChunk(BaseModel):
    """A scored chunk returned by vector similarity search."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk: DocumentChunk
    score: float

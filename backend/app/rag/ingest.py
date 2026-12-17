# filepath: backend/app/rag/ingest.py
"""
PlaceMate — RAG Ingestion Pipeline (Step 5.2)
=============================================

Idempotent pipeline: load curated files -> chunk -> embed -> upsert into store.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path

from app.rag.chunking import (
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    chunk_document,
)
from app.rag.embeddings import EmbeddingInterface
from app.rag.loaders import load_knowledge_dir
from app.rag.metadata import DocumentChunk
from app.rag.vector_store import VectorStoreInterface

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestSummary:
    """Counters from one directory ingestion run."""

    documents_loaded: int
    chunks_upserted: int
    total_chunks_in_store: int


def ingest_directory(
    source_dir: Path,
    *,
    store: VectorStoreInterface,
    embedder: EmbeddingInterface,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> IngestSummary:
    """Load, chunk, embed, and upsert all valid files under *source_dir*."""
    documents = load_knowledge_dir(source_dir)
    all_chunks: list[DocumentChunk] = []
    for doc in documents:
        all_chunks.extend(
            chunk_document(
                doc,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
        )

    if not all_chunks:
        total = store.count()
        logger.info(
            "event=rag_ingested docs=%d chunks=0 total=%d",
            len(documents),
            total,
        )
        return IngestSummary(
            documents_loaded=len(documents),
            chunks_upserted=0,
            total_chunks_in_store=total,
        )

    vectors = embedder.embed_documents([chunk.text for chunk in all_chunks])
    upserted = store.upsert(all_chunks, vectors)
    total = store.count()
    logger.info(
        "event=rag_ingested docs=%d chunks=%d total=%d",
        len(documents),
        upserted,
        total,
    )
    return IngestSummary(
        documents_loaded=len(documents),
        chunks_upserted=upserted,
        total_chunks_in_store=total,
    )

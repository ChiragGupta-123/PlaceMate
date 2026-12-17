# filepath: backend/app/rag/__init__.py
"""
PlaceMate — RAG Package (Phase 5)
=================================

Curated interview-knowledge ingestion and metadata-aware retrieval.
"""

from app.rag.chunking import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE, chunk_document, chunk_text
from app.rag.embeddings import EmbeddingInterface, FakeEmbeddings, LocalEmbeddings
from app.rag.ingest import IngestSummary, ingest_directory
from app.rag.loaders import RagLoadError, load_knowledge_dir, load_knowledge_file
from app.rag.metadata import ChunkMetadata, DocumentChunk, RawDocument, RetrievedChunk
from app.rag.retriever import (
    RagRetriever,
    RetrieverInterface,
    get_retriever,
    reset_retriever,
    set_retriever,
)
from app.rag.vector_store import SQLiteVectorStore, VectorStoreInterface

__all__ = [
    "ChunkMetadata",
    "DEFAULT_CHUNK_OVERLAP",
    "DEFAULT_CHUNK_SIZE",
    "DocumentChunk",
    "EmbeddingInterface",
    "FakeEmbeddings",
    "IngestSummary",
    "LocalEmbeddings",
    "RagLoadError",
    "RagRetriever",
    "RawDocument",
    "RetrievedChunk",
    "RetrieverInterface",
    "SQLiteVectorStore",
    "VectorStoreInterface",
    "chunk_document",
    "chunk_text",
    "get_retriever",
    "ingest_directory",
    "load_knowledge_dir",
    "load_knowledge_file",
    "reset_retriever",
    "set_retriever",
]

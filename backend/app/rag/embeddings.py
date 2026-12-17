# filepath: backend/app/rag/embeddings.py
"""
PlaceMate — Offline Deterministic Embeddings (Step 5.2)
=======================================================

Provides the ``EmbeddingInterface`` protocol and an offline, dependency-free
``LocalEmbeddings`` implementation using signed token + character n-gram
feature hashing.  No external API calls, no model downloads, and no LLM SDK
imports.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Mapping, Protocol, Sequence, runtime_checkable

DEFAULT_EMBEDDING_DIM: int = 256
_TOKEN_RE = re.compile(r"[a-z0-9_]+")


@runtime_checkable
class EmbeddingInterface(Protocol):
    """Contract for text embedding providers."""

    @property
    def dimension(self) -> int: ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def _features(text: str) -> list[str]:
    """Extract normalized word tokens and char trigrams for feature hashing."""
    tokens = _TOKEN_RE.findall(text.lower())
    feats: list[str] = []
    for tok in tokens:
        feats.append(f"w:{tok}")
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                feats.append(f"g:{tok[i : i + 3]}")
    return feats


class LocalEmbeddings:
    """Deterministic L2-normalized feature-hashing embedder (100% offline)."""

    def __init__(self, dimension: int = DEFAULT_EMBEDDING_DIM) -> None:
        if dimension <= 0:
            raise ValueError("embedding dimension must be positive")
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_one(text)

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dimension
        feats = _features(text)
        if not feats:
            return vec

        for feat in feats:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "little") % self._dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            weight = 2.0 if feat.startswith("w:") else 1.0
            vec[bucket] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            return vec
        return [v / norm for v in vec]


class FakeEmbeddings:
    """Scripted embedder for deterministic unit tests."""

    def __init__(
        self,
        mapping: Mapping[str, Sequence[float]] | None = None,
        *,
        dimension: int = 4,
    ) -> None:
        if dimension <= 0:
            raise ValueError("embedding dimension must be positive")
        self._dimension = dimension
        self._mapping = {k: [float(x) for x in v] for k, v in (mapping or {}).items()}
        for vec in self._mapping.values():
            if len(vec) != dimension:
                raise ValueError("mapped embedding dimension mismatch")
        self._fallback = LocalEmbeddings(dimension=dimension)

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        if text in self._mapping:
            return list(self._mapping[text])
        return self._fallback.embed_query(text)

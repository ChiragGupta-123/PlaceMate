# filepath: backend/app/rag/loaders.py
"""
PlaceMate — RAG Knowledge Loaders (Step 5.1)
============================================

Loads curated ``.md`` / ``.txt`` interview knowledge documents from disk,
enforcing path containment and rejecting hidden-test/rubric/secret markers.
"""

from __future__ import annotations

from pathlib import Path

from app.rag.metadata import (
    ChunkMetadata,
    RawDocument,
    contains_forbidden_knowledge,
)

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".md", ".txt"})

_FRONTMATTER_FIELDS: frozenset[str] = frozenset(
    {"title", "company", "role", "phase", "topic", "difficulty"}
)


class RagLoadError(ValueError):
    """Raised when a knowledge file is unsafe, unreadable, or malformed."""


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, str], str]:
    """Parse an optional ``---`` key:value frontmatter block at file top."""
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, normalized.strip()

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        return {}, normalized.strip()

    meta: dict[str, str] = {}
    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        clean_key = key.strip().lower()
        clean_val = val.strip().strip('"').strip("'")
        if clean_key in _FRONTMATTER_FIELDS and clean_val:
            meta[clean_key] = clean_val

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def load_knowledge_file(path: Path, *, root: Path) -> RawDocument:
    """Load and validate a single knowledge file contained under *root*."""
    resolved_root = root.resolve()
    resolved_file = path.resolve()

    if not resolved_file.is_relative_to(resolved_root):
        raise RagLoadError("knowledge file escapes the configured root directory")
    if not resolved_file.is_file():
        raise RagLoadError(f"knowledge file not found: {resolved_file.name}")
    if resolved_file.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise RagLoadError(
            f"unsupported knowledge file extension: {resolved_file.suffix}"
        )

    raw_text = resolved_file.read_text(encoding="utf-8")
    if contains_forbidden_knowledge(raw_text):
        raise RagLoadError(
            f"forbidden content detected in knowledge file: {resolved_file.name}"
        )

    meta_dict, body = _parse_frontmatter(raw_text)
    if not body:
        raise RagLoadError(f"knowledge file is empty: {resolved_file.name}")

    rel_path = resolved_file.relative_to(resolved_root)
    doc_id = rel_path.with_suffix("").as_posix().replace("/", "__")
    metadata = ChunkMetadata(
        doc_id=doc_id,
        source=rel_path.as_posix(),
        title=meta_dict.get("title", rel_path.stem.replace("_", " ").title()),
        company=meta_dict.get("company", "").lower(),
        role=meta_dict.get("role", "").lower(),
        phase=meta_dict.get("phase", "").lower(),
        topic=meta_dict.get("topic", "").lower(),
        difficulty=meta_dict.get("difficulty", "").lower(),
    )
    return RawDocument(doc_id=doc_id, content=body, metadata=metadata)


def load_knowledge_dir(root: Path) -> list[RawDocument]:
    """Load all valid knowledge files under *root* in deterministic sorted order."""
    if not root.is_dir():
        return []

    resolved_root = root.resolve()
    files = sorted(
        (
            p
            for p in resolved_root.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        ),
        key=lambda p: p.relative_to(resolved_root).as_posix(),
    )
    return [load_knowledge_file(path, root=resolved_root) for path in files]

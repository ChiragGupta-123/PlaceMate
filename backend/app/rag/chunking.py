# filepath: backend/app/rag/chunking.py
"""
PlaceMate — Deterministic RAG Chunker (Step 5.1)
================================================

Heading- and paragraph-aware text chunker with bounded size and overlap.
Default chunk size (450 chars) fits within ``MAX_RETRIEVED_CHARS`` (500).
"""

from __future__ import annotations

import re

from app.rag.metadata import DocumentChunk, RawDocument

DEFAULT_CHUNK_SIZE: int = 450
DEFAULT_CHUNK_OVERLAP: int = 60

_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*$")


def chunk_text(
    text: str,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Split *text* deterministically into chunks of at most *chunk_size* chars."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must satisfy 0 <= chunk_overlap < chunk_size")

    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        if len(para) <= chunk_size:
            units.append(para)
        else:
            units.extend(_split_long_paragraph(para, chunk_size, chunk_overlap))

    chunks: list[str] = []
    current = ""
    for unit in units:
        if not current:
            current = unit
            continue
        candidate = f"{current}\n\n{unit}"
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        chunks.append(current)
        overlap_tail = _tail_for_overlap(current, chunk_overlap)
        if overlap_tail and len(overlap_tail) + 2 + len(unit) <= chunk_size:
            current = f"{overlap_tail}\n\n{unit}"
        else:
            current = unit

    if current:
        chunks.append(current)
    return chunks


def _split_long_paragraph(
    paragraph: str, chunk_size: int, chunk_overlap: int
) -> list[str]:
    """Split an oversized paragraph on word boundaries without losing progress."""
    pieces: list[str] = []
    start = 0
    length = len(paragraph)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            split_at = paragraph.rfind(" ", start, end + 1)
            if split_at > start:
                end = split_at
        piece = paragraph[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= length:
            break
        next_start = max(start + 1, end - chunk_overlap)
        # Align forward past leading spaces so slices start cleanly on a word.
        while next_start < length and paragraph[next_start] == " ":
            next_start += 1
        start = next_start
    return pieces


def _tail_for_overlap(text: str, overlap: int) -> str:
    if overlap <= 0:
        return ""
    if len(text) <= overlap:
        return text
    tail = text[-overlap:]
    space_idx = tail.find(" ")
    if 0 <= space_idx < len(tail) - 1:
        tail = tail[space_idx + 1 :]
    return tail.strip()


def _split_sections(content: str) -> list[tuple[str, str]]:
    """Split Markdown content into ``(heading, body)`` sections."""
    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sections: list[tuple[str, str]] = []
    current_heading = ""
    buffer: list[str] = []

    for line in lines:
        match = _HEADING_RE.match(line)
        if match:
            body = "\n".join(buffer).strip()
            if body:
                sections.append((current_heading, body))
            current_heading = match.group(2).strip()
            buffer = []
        else:
            buffer.append(line)

    tail = "\n".join(buffer).strip()
    if tail:
        sections.append((current_heading, tail))
    return sections


def chunk_document(
    document: RawDocument,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[DocumentChunk]:
    """Chunk a ``RawDocument`` into deterministic, metadata-preserving chunks."""
    sections = _split_sections(document.content)
    chunks: list[DocumentChunk] = []
    index = 0

    for heading, section_body in sections:
        section_meta = (
            document.metadata.model_copy(update={"heading": heading})
            if heading
            else document.metadata
        )
        for piece in chunk_text(
            section_body,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        ):
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{document.doc_id}#{index}",
                    index=index,
                    text=piece,
                    metadata=section_meta,
                )
            )
            index += 1

    return chunks

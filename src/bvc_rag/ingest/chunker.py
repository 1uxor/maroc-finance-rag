"""Text chunking with metadata propagation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from bvc_rag.ingest.parser import PageContent, tables_as_markdown

# Defaults: ~512 tokens ≈ 2000 chars for French text
DEFAULT_CHUNK_SIZE = 2000
DEFAULT_CHUNK_OVERLAP = 200


@dataclass
class Chunk:
    """A text chunk ready for embedding."""

    text: str
    chunk_id: str
    metadata: dict = field(default_factory=dict)


def _make_chunk_id(source_file: str, page_num: int, chunk_index: int) -> str:
    """Deterministic chunk ID from source + page + index."""
    key = f"{source_file}:p{page_num}:c{chunk_index}"
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _split_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks, breaking at paragraph/sentence boundaries."""
    if len(text) <= chunk_size:
        return [text] if text.strip() else []

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size

        # Try to break at a paragraph boundary
        if end < len(text):
            # Look for paragraph break near the end
            para_break = text.rfind("\n\n", start + chunk_size // 2, end)
            if para_break != -1:
                end = para_break + 1
            else:
                # Fall back to sentence boundary (period + space/newline)
                sent_break = text.rfind(". ", start + chunk_size // 2, end)
                if sent_break != -1:
                    end = sent_break + 2
                else:
                    # Fall back to any newline
                    nl_break = text.rfind("\n", start + chunk_size // 2, end)
                    if nl_break != -1:
                        end = nl_break + 1

        chunk_text = text[start:end].strip()
        if chunk_text:
            chunks.append(chunk_text)

        # Advance with overlap
        start = max(start + 1, end - chunk_overlap)

    return chunks


def chunk_pages(
    pages: list[PageContent],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[Chunk]:
    """Split pages into chunks, preserving metadata.

    Text and tables are chunked separately. Tables are serialized as markdown.
    """
    chunks: list[Chunk] = []

    for page in pages:
        source = page.metadata.get("source_file", "unknown")
        page_num = page.metadata.get("page_num", 0)
        chunk_idx = 0

        # Text chunks
        if page.text.strip():
            text_parts = _split_text(page.text, chunk_size, chunk_overlap)
            for part in text_parts:
                chunks.append(
                    Chunk(
                        text=part,
                        chunk_id=_make_chunk_id(source, page_num, chunk_idx),
                        metadata={**page.metadata, "chunk_type": "text"},
                    )
                )
                chunk_idx += 1

        # Table chunks (each table as a separate chunk)
        table_mds = tables_as_markdown(page)
        for table_md in table_mds:
            # If table is too large, split it too
            if len(table_md) > chunk_size:
                parts = _split_text(table_md, chunk_size, chunk_overlap)
            else:
                parts = [table_md]
            for part in parts:
                chunks.append(
                    Chunk(
                        text=part,
                        chunk_id=_make_chunk_id(source, page_num, chunk_idx),
                        metadata={**page.metadata, "chunk_type": "table"},
                    )
                )
                chunk_idx += 1

    return chunks

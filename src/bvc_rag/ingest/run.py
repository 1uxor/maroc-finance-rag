"""Ingestion CLI: parse PDFs → chunks → JSONL.

Usage:
    python -m bvc_rag.ingest.run                          # fixtures
    python -m bvc_rag.ingest.run --source data/raw        # real PDFs
    python -m bvc_rag.ingest.run --output data/chunks.jsonl
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from bvc_rag.ingest.chunker import Chunk, chunk_pages
from bvc_rag.ingest.parser import parse_pdf

DEFAULT_SOURCE = Path("tests/fixtures")
DEFAULT_OUTPUT = Path("data/chunks.jsonl")


def _chunk_to_dict(chunk: Chunk) -> dict:
    """Serialize a Chunk to a JSON-compatible dict."""
    return {
        "chunk_id": chunk.chunk_id,
        "text": chunk.text,
        "metadata": chunk.metadata,
    }


def run(source_dir: Path, output_path: Path, chunk_size: int, chunk_overlap: int) -> None:
    """Parse all PDFs in source_dir, chunk, and write to JSONL."""
    pdfs = sorted(source_dir.glob("*.pdf"))
    if not pdfs:
        print(f"No PDFs found in {source_dir}")
        return

    print(f"Found {len(pdfs)} PDF(s) in {source_dir}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    all_chunks: list[Chunk] = []
    stats: Counter = Counter()

    for pdf_path in pdfs:
        print(f"  Parsing {pdf_path.name}...", end=" ", flush=True)
        pages = parse_pdf(pdf_path)
        chunks = chunk_pages(pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        all_chunks.extend(chunks)

        n_text = sum(1 for c in chunks if c.metadata.get("chunk_type") == "text")
        n_table = sum(1 for c in chunks if c.metadata.get("chunk_type") == "table")
        ticker = chunks[0].metadata.get("ticker", "?") if chunks else "?"
        print(f"{len(pages)} pages -> {len(chunks)} chunks ({n_text} text, {n_table} table)")

        stats[ticker] += len(chunks)

    # Write JSONL
    with open(output_path, "w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(json.dumps(_chunk_to_dict(chunk), ensure_ascii=False) + "\n")

    print(f"\nTotal: {len(all_chunks)} chunks written to {output_path}")
    print("Per ticker:")
    for ticker, count in sorted(stats.items()):
        print(f"  {ticker}: {count}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest PDFs into chunks")
    parser.add_argument(
        "--source", type=Path, default=DEFAULT_SOURCE,
        help=f"Directory with PDFs (default: {DEFAULT_SOURCE})",
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT,
        help=f"Output JSONL path (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument("--chunk-size", type=int, default=2000)
    parser.add_argument("--chunk-overlap", type=int, default=200)
    args = parser.parse_args()

    run(args.source, args.output, args.chunk_size, args.chunk_overlap)


if __name__ == "__main__":
    main()

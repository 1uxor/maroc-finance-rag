"""Indexation CLI: load chunks from JSONL → embed → upsert to Qdrant.

Usage:
    python -m bvc_rag.index.run                           # default chunks file
    python -m bvc_rag.index.run --input data/chunks.jsonl --recreate
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from bvc_rag.config import get_settings
from bvc_rag.index.embedder import embed_texts, get_embedding_dim
from bvc_rag.index.qdrant import ensure_collection, get_client, upsert_chunks

DEFAULT_INPUT = Path("data/chunks.jsonl")


def load_chunks(path: Path) -> list[dict]:
    """Load chunks from a JSONL file."""
    chunks = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    return chunks


def run(input_path: Path, recreate: bool, batch_size: int) -> None:
    """Embed chunks and index them in Qdrant."""
    settings = get_settings()

    chunks = load_chunks(input_path)
    if not chunks:
        print(f"No chunks found in {input_path}")
        return
    print(f"Loaded {len(chunks)} chunks from {input_path}")

    # Embed
    texts = [c["text"] for c in chunks]
    print(f"Embedding {len(texts)} chunks with {settings.embedding_model}...")
    embeddings = embed_texts(texts, batch_size=batch_size)
    dim = get_embedding_dim()
    print(f"Embedding dimension: {dim}")

    # Index
    client = get_client()
    collection = settings.qdrant_collection
    ensure_collection(client, collection, vector_size=dim, recreate=recreate)

    chunk_ids = [c["chunk_id"] for c in chunks]
    payloads = [{**c["metadata"], "text": c["text"]} for c in chunks]

    print(f"Upserting to Qdrant collection '{collection}'...")
    n = upsert_chunks(client, collection, chunk_ids, embeddings, payloads)
    print(f"Done: {n} points indexed.")

    info = client.get_collection(collection)
    print(f"Collection '{collection}': {info.points_count} points total")


def main() -> None:
    parser = argparse.ArgumentParser(description="Index chunks into Qdrant")
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT,
        help=f"Input JSONL path (default: {DEFAULT_INPUT})",
    )
    parser.add_argument(
        "--recreate", action="store_true",
        help="Recreate the collection (delete existing data)",
    )
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    run(args.input, args.recreate, args.batch_size)


if __name__ == "__main__":
    main()

"""Qdrant vector store operations."""

from __future__ import annotations

import numpy as np
from qdrant_client import QdrantClient, models

from bvc_rag.config import get_settings


def get_client(url: str | None = None) -> QdrantClient:
    """Create a Qdrant client. Pass `:memory:` for in-memory testing."""
    if url == ":memory:":
        return QdrantClient(location=":memory:")
    settings = get_settings()
    return QdrantClient(url=url or settings.qdrant_url)


def ensure_collection(
    client: QdrantClient,
    collection_name: str,
    vector_size: int,
    recreate: bool = False,
) -> None:
    """Create collection if it doesn't exist. Optionally recreate."""
    if recreate and client.collection_exists(collection_name):
        client.delete_collection(collection_name)

    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=vector_size,
                distance=models.Distance.COSINE,
            ),
        )


def upsert_chunks(
    client: QdrantClient,
    collection_name: str,
    chunk_ids: list[str],
    embeddings: np.ndarray,
    payloads: list[dict],
    batch_size: int = 100,
) -> int:
    """Upsert embedded chunks into Qdrant. Returns number of points upserted."""
    total = 0
    for i in range(0, len(chunk_ids), batch_size):
        batch_end = min(i + batch_size, len(chunk_ids))
        points = [
            models.PointStruct(
                id=j,
                vector=embeddings[j].tolist(),
                payload={**payloads[j], "chunk_id": chunk_ids[j]},
            )
            for j in range(i, batch_end)
        ]
        client.upsert(collection_name=collection_name, points=points)
        total += len(points)
    return total

"""Dense retrieval via Qdrant vector search."""

from __future__ import annotations

from qdrant_client import QdrantClient

from bvc_rag.index.embedder import embed_texts


def dense_search(
    query: str,
    client: QdrantClient,
    collection_name: str,
    top_k: int = 20,
) -> list[dict]:
    """Embed query and search Qdrant. Returns list of dicts with payload + score."""
    query_vec = embed_texts([query])[0]

    results = client.query_points(
        collection_name=collection_name,
        query=query_vec.tolist(),
        limit=top_k,
        with_payload=True,
    )

    hits = []
    for point in results.points:
        hit = {**point.payload, "dense_score": point.score}
        hits.append(hit)
    return hits

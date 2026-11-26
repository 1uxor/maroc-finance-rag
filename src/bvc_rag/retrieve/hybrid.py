"""Hybrid retrieval: combine dense + BM25, then rerank."""

from __future__ import annotations

from qdrant_client import QdrantClient

from bvc_rag.retrieve.bm25 import BM25Index
from bvc_rag.retrieve.dense import dense_search
from bvc_rag.retrieve.reranker import rerank


def _merge_results(
    dense_hits: list[dict],
    bm25_hits: list[dict],
    dense_weight: float = 0.5,
) -> list[dict]:
    """Merge dense and BM25 results using Reciprocal Rank Fusion (RRF).

    RRF score = sum(1 / (k + rank)) across both lists.
    """
    k = 60  # RRF constant

    # Build chunk_id -> merged result
    merged: dict[str, dict] = {}

    for rank, hit in enumerate(dense_hits):
        cid = hit.get("chunk_id", str(rank))
        if cid not in merged:
            merged[cid] = {**hit, "rrf_score": 0.0}
        merged[cid]["rrf_score"] += 1.0 / (k + rank + 1)

    for rank, hit in enumerate(bm25_hits):
        cid = hit.get("chunk_id", f"bm25_{rank}")
        if cid not in merged:
            merged[cid] = {**hit, "rrf_score": 0.0}
        merged[cid]["rrf_score"] += 1.0 / (k + rank + 1)

    # Sort by RRF score
    results = sorted(merged.values(), key=lambda x: x["rrf_score"], reverse=True)
    return results


def hybrid_retrieve(
    query: str,
    client: QdrantClient,
    collection_name: str,
    bm25_index: BM25Index | None = None,
    top_k_retrieve: int = 20,
    top_k_rerank: int = 5,
    use_reranker: bool = True,
) -> list[dict]:
    """Full retrieval pipeline: dense + BM25 fusion + reranking.

    If bm25_index is None, falls back to dense-only retrieval.
    """
    # Dense search
    dense_hits = dense_search(query, client, collection_name, top_k=top_k_retrieve)

    # BM25 search (optional)
    if bm25_index is not None:
        bm25_hits = bm25_index.search(query, top_k=top_k_retrieve)
        candidates = _merge_results(dense_hits, bm25_hits)[:top_k_retrieve]
    else:
        candidates = dense_hits

    # Rerank (optional)
    if use_reranker and candidates:
        return rerank(query, candidates, top_k=top_k_rerank)

    return candidates[:top_k_rerank]

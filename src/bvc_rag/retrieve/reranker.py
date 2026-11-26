"""Cross-encoder reranking using BGE-reranker-v2-m3."""

from __future__ import annotations

from sentence_transformers import CrossEncoder

from bvc_rag.config import get_settings

_reranker: CrossEncoder | None = None


def get_reranker() -> CrossEncoder:
    """Load the reranker model (cached as module singleton)."""
    global _reranker  # noqa: PLW0603
    if _reranker is None:
        settings = get_settings()
        _reranker = CrossEncoder(settings.reranker_model)
    return _reranker


def rerank(
    query: str,
    chunks: list[dict],
    top_k: int = 5,
    model: CrossEncoder | None = None,
) -> list[dict]:
    """Rerank chunks by cross-encoder relevance. Returns top_k chunks."""
    if not chunks:
        return []

    m = model or get_reranker()
    pairs = [(query, c["text"]) for c in chunks]
    scores = m.predict(pairs)

    # Attach scores and sort
    scored = []
    for chunk, score in zip(chunks, scores):
        scored.append({**chunk, "rerank_score": float(score)})
    scored.sort(key=lambda x: x["rerank_score"], reverse=True)

    return scored[:top_k]

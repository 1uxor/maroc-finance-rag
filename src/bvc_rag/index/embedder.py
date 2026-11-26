"""Embedding service using sentence-transformers."""

from __future__ import annotations

import numpy as np
from sentence_transformers import SentenceTransformer

from bvc_rag.config import get_settings

_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    """Load the embedding model (cached as module singleton)."""
    global _model  # noqa: PLW0603
    if _model is None:
        settings = get_settings()
        _model = SentenceTransformer(settings.embedding_model)
    return _model


def embed_texts(
    texts: list[str],
    batch_size: int = 32,
    model: SentenceTransformer | None = None,
) -> np.ndarray:
    """Embed a list of texts. Returns array of shape (n, dim)."""
    m = model or get_model()
    embeddings = m.encode(texts, batch_size=batch_size, show_progress_bar=len(texts) > 100)
    return np.array(embeddings)


def get_embedding_dim(model: SentenceTransformer | None = None) -> int:
    """Return the embedding dimension of the model."""
    m = model or get_model()
    return m.get_sentence_embedding_dimension()

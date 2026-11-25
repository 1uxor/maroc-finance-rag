"""Tests for configuration loading."""

from bvc_rag.config import Settings


def test_default_settings():
    """Settings should load with defaults when no .env exists."""
    s = Settings(
        _env_file=None,  # type: ignore[call-arg]
    )
    assert s.llm_backend == "openai"
    assert s.qdrant_collection == "bvc_reports"
    assert s.retrieval_top_k == 20
    assert s.rerank_top_k == 5


def test_embedding_model_default():
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.embedding_model == "BAAI/bge-m3"

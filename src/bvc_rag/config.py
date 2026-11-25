"""Centralized configuration loaded from environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # LLM
    llm_backend: str = "openai"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "mistral"

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "bvc_reports"

    # Models
    embedding_model: str = "BAAI/bge-m3"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"

    # Retrieval
    retrieval_top_k: int = 20
    rerank_top_k: int = 5

    # Paths
    sql_db_path: str = "data/financials.db"
    data_dir: Path = Path("data")
    raw_dir: Path = Path("data/raw")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()

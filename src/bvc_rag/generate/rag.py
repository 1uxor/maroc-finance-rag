"""End-to-end RAG pipeline: retrieve + generate."""

from __future__ import annotations

from dataclasses import dataclass, field

from qdrant_client import QdrantClient

from bvc_rag.generate.llm import chat_completion
from bvc_rag.generate.prompt import build_messages
from bvc_rag.retrieve.bm25 import BM25Index
from bvc_rag.retrieve.hybrid import hybrid_retrieve


@dataclass
class RAGResponse:
    """Structured response from the RAG pipeline."""

    answer: str
    sources: list[dict] = field(default_factory=list)
    query: str = ""


def ask(
    query: str,
    client: QdrantClient,
    collection_name: str,
    bm25_index: BM25Index | None = None,
    top_k_retrieve: int = 20,
    top_k_rerank: int = 5,
    use_reranker: bool = True,
) -> RAGResponse:
    """Full RAG pipeline: retrieve relevant chunks, then generate an answer."""
    # Retrieve
    chunks = hybrid_retrieve(
        query=query,
        client=client,
        collection_name=collection_name,
        bm25_index=bm25_index,
        top_k_retrieve=top_k_retrieve,
        top_k_rerank=top_k_rerank,
        use_reranker=use_reranker,
    )

    # Generate
    messages = build_messages(query, chunks)
    answer = chat_completion(messages)

    # Build sources list
    sources = [
        {
            "source_file": c.get("source_file", "?"),
            "page_num": c.get("page_num", "?"),
            "ticker": c.get("ticker", "?"),
            "year": c.get("year", "?"),
            "score": c.get("rerank_score", c.get("rrf_score", c.get("dense_score", 0))),
        }
        for c in chunks
    ]

    return RAGResponse(answer=answer, sources=sources, query=query)

"""FastAPI application: /ask and /health endpoints."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from bvc_rag.config import get_settings
from bvc_rag.generate.router import RouterResponse, route
from bvc_rag.index.qdrant import get_client
from bvc_rag.retrieve.bm25 import BM25Index
from bvc_rag.sql.schema import get_connection, init_db

# Module-level state populated at startup
_state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load BM25 index and Qdrant client at startup."""
    settings = get_settings()
    chunks_path = Path("data/chunks.jsonl")

    _state["qdrant"] = get_client()
    _state["collection"] = settings.qdrant_collection
    _state["settings"] = settings

    if chunks_path.exists():
        _state["bm25"] = BM25Index.from_jsonl(chunks_path)
    else:
        _state["bm25"] = None

    # SQLite for structured financial data
    sql_conn = get_connection()
    init_db(sql_conn)
    _state["sql_conn"] = sql_conn

    yield
    _state.clear()


app = FastAPI(
    title="BVC-RAG API",
    description="Q&A sur les rapports annuels de la Bourse de Casablanca",
    version="0.1.0",
    lifespan=lifespan,
)


# ── Request / Response models ───────────────────────────────────────


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    top_k_retrieve: int = Field(default=20, ge=1, le=100)
    top_k_rerank: int = Field(default=5, ge=1, le=20)
    use_reranker: bool = True
    use_bm25: bool = True


class SourceInfo(BaseModel):
    source_file: str
    page_num: int | str
    ticker: str
    year: int | str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceInfo]
    query: str
    latency_ms: float
    intent: str = ""
    sql_query: str | None = None


class HealthResponse(BaseModel):
    status: str
    qdrant_connected: bool
    bm25_loaded: bool
    collection: str


# ── Endpoints ───────────────────────────────────────────────────────


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check: verify Qdrant connection and BM25 index."""
    qdrant_ok = False
    try:
        client = _state.get("qdrant")
        if client:
            client.get_collections()
            qdrant_ok = True
    except Exception:
        pass

    return HealthResponse(
        status="ok" if qdrant_ok else "degraded",
        qdrant_connected=qdrant_ok,
        bm25_loaded=_state.get("bm25") is not None,
        collection=_state.get("collection", ""),
    )


@app.post("/ask", response_model=AskResponse)
async def ask_endpoint(req: AskRequest):
    """Answer a question using the query router (RAG, SQL, or both)."""
    client = _state.get("qdrant")
    if not client:
        raise HTTPException(status_code=503, detail="Qdrant client not initialized")

    bm25 = _state.get("bm25") if req.use_bm25 else None

    start = time.perf_counter()
    try:
        result: RouterResponse = route(
            question=req.question,
            rag_kwargs={
                "client": client,
                "collection_name": _state["collection"],
                "bm25_index": bm25,
                "top_k_retrieve": req.top_k_retrieve,
                "top_k_rerank": req.top_k_rerank,
                "use_reranker": req.use_reranker,
            },
            sql_conn=_state.get("sql_conn"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    elapsed_ms = (time.perf_counter() - start) * 1000

    sources = [
        SourceInfo(
            source_file=s.get("source_file", "?"),
            page_num=s.get("page_num", "?"),
            ticker=s.get("ticker", "?"),
            year=s.get("year", "?"),
            score=round(s.get("score", 0), 4),
        )
        for s in result.sources
    ]

    return AskResponse(
        answer=result.answer,
        sources=sources,
        query=result.query,
        latency_ms=round(elapsed_ms, 1),
        intent=result.intent,
        sql_query=result.sql_query,
    )

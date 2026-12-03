"""Tests for the FastAPI endpoints."""

from __future__ import annotations

from contextlib import asynccontextmanager
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from bvc_rag.api.main import _state, app


@asynccontextmanager
async def _noop_lifespan(app):
    yield


@pytest.fixture
def client():
    """Create a test client with mocked state, bypassing lifespan."""
    # Mock Qdrant client
    mock_qdrant = MagicMock()
    mock_qdrant.get_collections.return_value = MagicMock()

    # Bypass lifespan to avoid real Qdrant/BM25 init
    app.router.lifespan_context = _noop_lifespan

    _state["qdrant"] = mock_qdrant
    _state["collection"] = "test_collection"
    _state["bm25"] = None
    _state["settings"] = MagicMock()

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

    _state.clear()


class TestHealthEndpoint:
    def test_health_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["qdrant_connected"] is True
        assert data["collection"] == "test_collection"

    def test_health_degraded_no_qdrant(self):
        _state.clear()
        _state["collection"] = ""
        app.router.lifespan_context = _noop_lifespan
        with TestClient(app, raise_server_exceptions=False) as c:
            resp = c.get("/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "degraded"
            assert data["qdrant_connected"] is False
        _state.clear()


class TestAskEndpoint:
    def test_ask_validation_short_question(self, client):
        """Question too short should return 422."""
        resp = client.post("/ask", json={"question": "ab"})
        assert resp.status_code == 422

    def test_ask_validation_missing_question(self, client):
        """Missing question should return 422."""
        resp = client.post("/ask", json={})
        assert resp.status_code == 422

    @patch("bvc_rag.api.main.route")
    def test_ask_success(self, mock_route, client):
        """Successful ask should return structured response."""
        from bvc_rag.generate.router import RouterResponse

        mock_route.return_value = RouterResponse(
            answer="Le PNB est de 30 milliards MAD [ATW_2023, p.5]",
            sources=[
                {
                    "source_file": "ATW_2023_rapport_annuel.pdf",
                    "page_num": 5,
                    "ticker": "ATW",
                    "year": 2023,
                    "score": 0.95,
                }
            ],
            query="Quel est le PNB ?",
            intent="qualitative",
        )

        resp = client.post("/ask", json={"question": "Quel est le PNB ?"})
        assert resp.status_code == 200
        data = resp.json()
        assert "30 milliards MAD" in data["answer"]
        assert len(data["sources"]) == 1
        assert data["sources"][0]["ticker"] == "ATW"
        assert data["latency_ms"] >= 0
        assert data["query"] == "Quel est le PNB ?"
        assert data["intent"] == "qualitative"

    def test_ask_no_qdrant_returns_503(self):
        """Ask without Qdrant should return 503."""
        _state.clear()
        app.router.lifespan_context = _noop_lifespan
        with TestClient(app, raise_server_exceptions=False) as c:
            resp = c.post("/ask", json={"question": "test question"})
            assert resp.status_code == 503
        _state.clear()

    @patch("bvc_rag.api.main.route")
    def test_ask_with_custom_params(self, mock_route, client):
        """Custom retrieval parameters should be accepted."""
        from bvc_rag.generate.router import RouterResponse

        mock_route.return_value = RouterResponse(
            answer="Reponse", sources=[], query="test", intent="qualitative",
        )

        resp = client.post(
            "/ask",
            json={
                "question": "test question",
                "top_k_retrieve": 10,
                "top_k_rerank": 3,
                "use_reranker": False,
                "use_bm25": False,
            },
        )
        assert resp.status_code == 200
        # Verify route was called with correct rag_kwargs
        call_kwargs = mock_route.call_args[1]
        rag_kwargs = call_kwargs["rag_kwargs"]
        assert rag_kwargs["top_k_retrieve"] == 10
        assert rag_kwargs["top_k_rerank"] == 3
        assert rag_kwargs["use_reranker"] is False
        assert rag_kwargs["bm25_index"] is None

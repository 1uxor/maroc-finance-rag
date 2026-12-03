"""Tests for the query router: classification and dispatch."""

from __future__ import annotations

from dataclasses import dataclass, field
from unittest.mock import MagicMock, patch

from bvc_rag.generate.router import RouterResponse, classify_query, route


class TestClassifyQuery:
    @patch("bvc_rag.generate.router.chat_completion")
    def test_numerical_question(self, mock_llm):
        mock_llm.return_value = "numerical"
        assert classify_query("Quel est le CA de IAM en 2023 ?") == "numerical"

    @patch("bvc_rag.generate.router.chat_completion")
    def test_qualitative_question(self, mock_llm):
        mock_llm.return_value = "qualitative"
        assert classify_query("Quelle est la strategie de ATW ?") == "qualitative"

    @patch("bvc_rag.generate.router.chat_completion")
    def test_mixed_question(self, mock_llm):
        mock_llm.return_value = "mixed"
        assert classify_query("Quel est le CA et pourquoi ?") == "mixed"

    @patch("bvc_rag.generate.router.chat_completion")
    def test_fallback_on_garbage(self, mock_llm):
        mock_llm.return_value = "Je ne sais pas"
        assert classify_query("blah") == "qualitative"


class TestRoute:
    @patch("bvc_rag.generate.router.sql_answer")
    @patch("bvc_rag.generate.router.classify_query")
    @patch("bvc_rag.generate.router.ask")
    def test_qualitative_routes_to_rag(self, mock_ask, mock_classify, mock_sql):
        from bvc_rag.generate.rag import RAGResponse

        mock_classify.return_value = "qualitative"
        mock_ask.return_value = RAGResponse(
            answer="Reponse RAG", sources=[{"ticker": "ATW"}], query="q"
        )

        result = route("q", rag_kwargs={"client": MagicMock(), "collection_name": "c"})
        assert result.intent == "qualitative"
        assert result.answer == "Reponse RAG"
        mock_ask.assert_called_once()
        mock_sql.assert_not_called()

    @patch("bvc_rag.generate.router.classify_query")
    @patch("bvc_rag.generate.router.sql_answer")
    def test_numerical_routes_to_sql(self, mock_sql, mock_classify):
        mock_classify.return_value = "numerical"
        mock_sql.return_value = {
            "sql": "SELECT ...",
            "rows": [{"value": 30200}],
            "answer": "Le PNB est 30200 MMAD",
            "error": None,
        }

        result = route(
            "Quel est le PNB ?",
            rag_kwargs={"client": MagicMock(), "collection_name": "c"},
        )
        assert result.intent == "numerical"
        assert "30200" in result.answer
        assert result.sql_query == "SELECT ..."

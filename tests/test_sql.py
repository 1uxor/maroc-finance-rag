"""Tests for the SQL module: schema, query generation, execution."""

from __future__ import annotations

import sqlite3
from unittest.mock import patch

import pytest

from bvc_rag.sql.query import _extract_sql, execute_sql, generate_sql, sql_answer
from bvc_rag.sql.schema import init_db


def _populated_conn() -> sqlite3.Connection:
    """Return an in-memory SQLite connection with test data."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_db(conn)
    rows = [
        ("ATW", "Attijariwafa Bank", 2023, "pnb", 30200, "MMAD"),
        ("ATW", "Attijariwafa Bank", 2022, "pnb", 28500, "MMAD"),
        ("IAM", "Maroc Telecom", 2023, "chiffre_affaires", 36800, "MMAD"),
        ("CSR", "Cosumar", 2023, "resultat_net", 1250, "MMAD"),
    ]
    for r in rows:
        conn.execute(
            "INSERT INTO financials (ticker, company_name, year, metric, value, unit) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            r,
        )
    conn.commit()
    return conn


class TestSchema:
    def test_init_db_creates_table(self):
        conn = sqlite3.connect(":memory:")
        init_db(conn)
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = [t[0] for t in tables]
        assert "financials" in table_names

    def test_init_db_idempotent(self):
        conn = sqlite3.connect(":memory:")
        init_db(conn)
        init_db(conn)  # should not raise


class TestExecuteSQL:
    def test_select_returns_results(self):
        conn = _populated_conn()
        rows = execute_sql(
            "SELECT * FROM financials WHERE ticker='ATW' AND metric='pnb'", conn
        )
        assert len(rows) == 2
        assert rows[0]["ticker"] == "ATW"

    def test_rejects_non_select(self):
        conn = sqlite3.connect(":memory:")
        with pytest.raises(ValueError, match="SELECT"):
            execute_sql("DROP TABLE financials", conn)

    def test_rejects_delete(self):
        conn = _populated_conn()
        with pytest.raises(ValueError, match="SELECT"):
            execute_sql("DELETE FROM financials", conn)


class TestExtractSQL:
    def test_plain_sql(self):
        assert _extract_sql("SELECT * FROM t") == "SELECT * FROM t"

    def test_markdown_fenced(self):
        text = "```sql\nSELECT * FROM t\n```"
        assert _extract_sql(text) == "SELECT * FROM t"

    def test_markdown_no_lang(self):
        text = "```\nSELECT * FROM t\n```"
        assert _extract_sql(text) == "SELECT * FROM t"


class TestGenerateSQL:
    @patch("bvc_rag.sql.query.chat_completion")
    def test_generates_valid_sql(self, mock_llm):
        mock_llm.return_value = (
            "SELECT value, unit FROM financials "
            "WHERE ticker='ATW' AND metric='pnb' AND year=2023"
        )
        sql = generate_sql("Quel est le PNB d'ATW en 2023 ?")
        assert sql.upper().startswith("SELECT")
        mock_llm.assert_called_once()


class TestSqlAnswer:
    @patch("bvc_rag.sql.query.format_sql_results")
    @patch("bvc_rag.sql.query.generate_sql")
    def test_full_pipeline(self, mock_gen, mock_format):
        mock_gen.return_value = (
            "SELECT value, unit FROM financials "
            "WHERE ticker='ATW' AND metric='pnb' AND year=2023"
        )
        mock_format.return_value = "Le PNB d'ATW en 2023 est de 30 200 MMAD."

        conn = _populated_conn()
        result = sql_answer("Quel est le PNB ?", conn)
        assert result["error"] is None
        assert len(result["rows"]) == 1
        assert result["rows"][0]["value"] == 30200
        assert "30 200" in result["answer"]

    @patch("bvc_rag.sql.query.generate_sql")
    def test_handles_invalid_sql(self, mock_gen):
        mock_gen.return_value = "SELECT * FROM nonexistent_table"
        conn = _populated_conn()
        result = sql_answer("test", conn)
        assert result["error"] is not None

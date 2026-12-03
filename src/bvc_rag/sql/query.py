"""Natural-language to SQL: generate and execute SQL queries."""

from __future__ import annotations

import re
import sqlite3

from bvc_rag.generate.llm import chat_completion
from bvc_rag.sql.prompts import FORMAT_SQL_RESULT_PROMPT, SQL_SYSTEM_PROMPT
from bvc_rag.sql.schema import get_connection


def generate_sql(question: str) -> str:
    """Use LLM to generate a SELECT query from a natural-language question."""
    messages = [
        {"role": "system", "content": SQL_SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    raw = chat_completion(messages, temperature=0.0, max_tokens=256)
    return _extract_sql(raw)


def _extract_sql(text: str) -> str:
    """Strip markdown code fences and extract the SQL query."""
    # Match ```sql ... ``` or ``` ... ```
    match = re.search(r"```(?:sql)?\s*\n?(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def execute_sql(sql: str, conn: sqlite3.Connection | None = None) -> list[dict]:
    """Execute a read-only SQL query and return results as list of dicts."""
    normalized = sql.strip().upper()
    if not normalized.startswith("SELECT"):
        raise ValueError("Only SELECT queries are allowed")

    c = conn or get_connection()
    cursor = c.execute(sql)
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def format_sql_results(question: str, rows: list[dict]) -> str:
    """Use LLM to format SQL results into a natural-language answer."""
    if not rows:
        return "Aucune donnee trouvee pour cette requete."

    results_text = "\n".join(str(row) for row in rows)
    prompt = FORMAT_SQL_RESULT_PROMPT.format(question=question, results=results_text)
    messages = [{"role": "user", "content": prompt}]
    return chat_completion(messages, temperature=0.1, max_tokens=512)


def sql_answer(question: str, conn: sqlite3.Connection | None = None) -> dict:
    """Full text-to-SQL pipeline: generate SQL, execute, format answer."""
    sql = generate_sql(question)
    try:
        rows = execute_sql(sql, conn)
    except Exception as e:
        return {"sql": sql, "rows": [], "answer": f"Erreur SQL : {e}", "error": str(e)}

    answer = format_sql_results(question, rows)
    return {"sql": sql, "rows": rows, "answer": answer, "error": None}

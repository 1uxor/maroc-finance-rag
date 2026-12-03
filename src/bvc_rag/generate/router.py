"""Query router: classify intent and dispatch to RAG, SQL, or both."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from bvc_rag.generate.llm import chat_completion
from bvc_rag.generate.rag import RAGResponse, ask
from bvc_rag.sql.query import sql_answer

ROUTER_SYSTEM_PROMPT = """\
Tu es un classifieur de questions sur les rapports annuels de la Bourse de Casablanca.

Classifie chaque question en EXACTEMENT un mot parmi :
- "numerical" : la question demande un chiffre precis, un KPI, un montant, \
un ratio, une comparaison de valeurs entre annees ou societes.
  Exemples : "Quel est le CA de IAM en 2023 ?", \
"Comparer le resultat net de ATW entre 2021 et 2023"
- "qualitative" : la question porte sur la strategie, les risques, la gouvernance, \
les perspectives, ou demande une explication narrative.
  Exemples : "Quelle est la strategie de Maroc Telecom en Afrique ?", \
"Quels risques identifie LHM ?"
- "mixed" : la question combine des aspects numeriques ET qualitatifs.
  Exemples : "Quel est le CA de Cosumar et comment explique-t-il cette evolution ?"

Reponds UNIQUEMENT par un seul mot : numerical, qualitative, ou mixed.
"""

MERGE_PROMPT = """\
Tu es un assistant financier. Combine les informations suivantes pour repondre \
a la question de l'utilisateur.

Question : {question}

Donnees chiffrees (SQL) :
{sql_answer}

Analyse qualitative (documents) :
{rag_answer}

Formule une reponse complete et coherente en francais, en integrant les chiffres \
et l'analyse narrative.
"""


@dataclass
class RouterResponse:
    """Unified response from the query router."""

    answer: str
    sources: list[dict] = field(default_factory=list)
    query: str = ""
    intent: str = ""
    sql_query: str | None = None
    sql_results: list[dict] | None = None


def classify_query(question: str) -> str:
    """Classify a question as qualitative, numerical, or mixed."""
    messages = [
        {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    raw = chat_completion(messages, temperature=0.0, max_tokens=20)
    intent = raw.strip().lower().rstrip(".")
    if intent not in ("qualitative", "numerical", "mixed"):
        return "qualitative"
    return intent


def route(
    question: str,
    *,
    rag_kwargs: dict,
    sql_conn: sqlite3.Connection | None = None,
) -> RouterResponse:
    """Route a question to the appropriate pipeline(s)."""
    intent = classify_query(question)

    if intent == "qualitative":
        rag_resp = ask(query=question, **rag_kwargs)
        return RouterResponse(
            answer=rag_resp.answer,
            sources=rag_resp.sources,
            query=question,
            intent=intent,
        )

    if intent == "numerical":
        sql_resp = sql_answer(question, sql_conn)
        return RouterResponse(
            answer=sql_resp["answer"],
            query=question,
            intent=intent,
            sql_query=sql_resp["sql"],
            sql_results=sql_resp["rows"],
        )

    # mixed: run both pipelines
    rag_resp = ask(query=question, **rag_kwargs)
    sql_resp = sql_answer(question, sql_conn)
    merged = _merge_answers(question, rag_resp.answer, sql_resp["answer"])
    return RouterResponse(
        answer=merged,
        sources=rag_resp.sources,
        query=question,
        intent=intent,
        sql_query=sql_resp["sql"],
        sql_results=sql_resp["rows"],
    )


def _merge_answers(question: str, rag_answer: str, sql_answer_text: str) -> str:
    """Merge RAG and SQL answers into a single coherent response."""
    prompt = MERGE_PROMPT.format(
        question=question,
        sql_answer=sql_answer_text,
        rag_answer=rag_answer,
    )
    messages = [{"role": "user", "content": prompt}]
    return chat_completion(messages, temperature=0.1, max_tokens=1024)

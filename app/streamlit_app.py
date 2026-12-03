"""Streamlit demo for BVC-RAG."""

from __future__ import annotations

import os

import httpx
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")


def main():
    st.set_page_config(page_title="BVC-RAG", page_icon="📊", layout="wide")

    st.title("BVC-RAG")
    st.markdown(
        "**Assistant Q&A sur les rapports annuels des societes cotees "
        "a la Bourse de Casablanca**"
    )

    # Sidebar settings
    with st.sidebar:
        st.header("Parametres")
        use_reranker = st.checkbox("Reranker", value=True)
        use_bm25 = st.checkbox("Recherche hybride (BM25)", value=True)
        top_k = st.slider("Nombre de sources", 1, 10, 5)

        st.divider()
        st.markdown("**Societes disponibles**")
        st.markdown(
            "ATW, IAM, LHM, CSR, LBV, BCP, MNG\n\n"
            "Annees : 2021-2023"
        )

        st.divider()
        st.caption("Projet portfolio Data/IA")

    # Main area
    question = st.text_input(
        "Posez votre question :",
        placeholder="Ex: Quel est le chiffre d'affaires de Maroc Telecom en 2023 ?",
    )

    if st.button("Rechercher", type="primary", disabled=not question):
        _ask(question, top_k, use_reranker, use_bm25)

    # Example questions
    st.divider()
    st.markdown("**Exemples de questions :**")
    examples = [
        "Quel est le Produit Net Bancaire d'Attijariwafa Bank en 2023 ?",
        "Quelle est la strategie de Maroc Telecom en Afrique ?",
        "Quel est le ratio de solvabilite de BCP en 2022 ?",
        "Combien Cosumar exporte-t-il de sucre ?",
        "Quels sont les risques identifies par LafargeHolcim Maroc ?",
    ]
    cols = st.columns(2)
    for i, ex in enumerate(examples):
        with cols[i % 2]:
            if st.button(ex, key=f"ex_{i}"):
                _ask(ex, top_k, use_reranker, use_bm25)


def _ask(question: str, top_k: int, use_reranker: bool, use_bm25: bool):
    """Send question to API and display results."""
    with st.spinner("Recherche en cours..."):
        try:
            resp = httpx.post(
                f"{API_URL}/ask",
                json={
                    "question": question,
                    "top_k_retrieve": 20,
                    "top_k_rerank": top_k,
                    "use_reranker": use_reranker,
                    "use_bm25": use_bm25,
                },
                timeout=120.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.ConnectError:
            st.error(
                "Impossible de se connecter a l'API. "
                "Verifiez que le serveur est lance (`make up` ou `uvicorn`)."
            )
            return
        except httpx.HTTPStatusError as e:
            st.error(f"Erreur API : {e.response.status_code} - {e.response.text}")
            return
        except Exception as e:
            st.error(f"Erreur : {e}")
            return

    # Display intent
    intent_labels = {
        "qualitative": "Qualitative (RAG)",
        "numerical": "Numerique (SQL)",
        "mixed": "Mixte (RAG + SQL)",
    }
    intent = data.get("intent", "")
    if intent:
        st.caption(f"Type de question : **{intent_labels.get(intent, intent)}**")

    # Display answer
    st.markdown("### Reponse")
    st.markdown(data["answer"])

    # Display SQL query if present
    if data.get("sql_query"):
        with st.expander("Requete SQL generee"):
            st.code(data["sql_query"], language="sql")

    # Display sources
    if data.get("sources"):
        st.markdown("### Sources")
        for s in data["sources"]:
            score = s.get("score", 0)
            st.markdown(
                f"- **{s['ticker']} {s['year']}** - "
                f"`{s['source_file']}`, page {s['page_num']} "
                f"(score: {score:.3f})"
            )

    # Latency
    st.caption(f"Latence : {data.get('latency_ms', 0):.0f} ms")


if __name__ == "__main__":
    main()

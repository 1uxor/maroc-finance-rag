# BVC-RAG — Assistant Q&A sur la Bourse de Casablanca

> Posez une question sur une société cotée. Le système répond avec la source exacte (document + page) — ou refuse s'il ne sait pas.

<!-- ![CI](https://github.com/YOUR_USERNAME/bvc-rag/actions/workflows/ci.yml/badge.svg) -->

## Quickstart

```bash
cp .env.example .env        # configurer les clés API
make data                    # télécharger les rapports annuels
docker compose up            # lance Qdrant + API + Streamlit
```

## Architecture

```mermaid
graph LR
    Q[Question utilisateur] --> R[Routeur]
    R -->|qualitatif| RAG[Pipeline RAG]
    R -->|chiffré| SQL[Requête SQL]
    R -->|mixte| BOTH[RAG + SQL]
    RAG --> E[Embeddings BGE-M3]
    E --> V[Qdrant]
    V --> RR[Reranker BGE]
    RR --> LLM[LLM + Citations]
    SQL --> DB[(SQLite)]
    DB --> LLM
    LLM --> A[Réponse avec sources]
```

## Stack

| Composant | Choix |
|---|---|
| Embeddings | BAAI/bge-m3 (multilingue FR/AR) |
| Vector store | Qdrant |
| Reranker | BAAI/bge-reranker-v2-m3 |
| LLM | OpenAI-compatible / Ollama |
| API | FastAPI |
| Démo | Streamlit |
| Évaluation | RAGAS + métriques custom |

## Données

Rapports annuels publics de sociétés cotées à la Bourse de Casablanca (2021-2023).
Voir `data/sources.yaml` pour la liste complète et `make data` pour le téléchargement.

## Évaluation

*Résultats à venir (Phase 6).*

## Choix techniques & limites

Voir [docs/decisions.md](docs/decisions.md).

---

*Projet portfolio Data/IA — Code explicite, pas de LangChain.*

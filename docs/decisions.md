# Decisions techniques

Ce fichier documente les choix techniques du projet et leur justification.

## D001 — Pas de LangChain
**Choix** : code explicite sans framework d'orchestration.
**Raison** : meilleure lisibilité pour un portfolio, contrôle total sur le pipeline, pas de magie cachée.

## D002 — BGE-M3 pour les embeddings
**Choix** : `BAAI/bge-m3` via sentence-transformers.
**Raison** : multilingue (FR + AR), dense + sparse dans un seul modèle, bonne performance sur MTEB.

## D003 — Qdrant comme vector store
**Choix** : Qdrant en Docker.
**Raison** : API simple, support hybride dense/sparse natif, pas de dépendance cloud.

## D004 — Abstraction LLM avec 2 backends
**Choix** : OpenAI-compatible API + Ollama, configurable via `.env`.
**Raison** : permet de tourner en local (Ollama) ou en production (API payante) sans changer le code.

## D005 — uv pour la gestion des dépendances
**Choix** : `uv` avec `pyproject.toml`.
**Raison** : rapide, standard PEP 621, remplace pip + venv en une commande.

## D006 — SQLite pour les données financières structurées
**Choix** : SQLite pour les chiffres extraits des tableaux.
**Raison** : zéro dépendance serveur, suffisant pour le volume de données, permet des requêtes SQL directes.

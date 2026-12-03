# BVC-RAG : Phases de Developpement

> Projet RAG (Retrieval-Augmented Generation) pour l'analyse des rapports annuels de societes cotees a la Bourse de Casablanca.

---

## Table des matieres

1. [Phase 0 — Scaffold](#phase-0--scaffold)
2. [Phase 1 — Sources de donnees](#phase-1--sources-de-donnees)
3. [Phase 2 — Ingestion & Indexation](#phase-2--ingestion--indexation)
4. [Phase 3 — Retrieval hybride & Generation RAG](#phase-3--retrieval-hybride--generation-rag)
5. [Phase 4 — API REST & Interface Streamlit](#phase-4--api-rest--interface-streamlit)
6. [Phase 5 — SQL & Routage intelligent](#phase-5--sql--routage-intelligent)
7. [Comment lancer le projet](#comment-lancer-le-projet)

---

## Phase 0 — Scaffold

**Objectif** : Poser les fondations du projet (structure, configuration, CI, conteneurisation).

**Ce qui a ete fait** :
- Structure du projet Python avec `src/bvc_rag/` comme package principal
- Gestion de configuration centralisee via Pydantic Settings (`src/bvc_rag/config.py`) — toutes les variables sont chargees depuis `.env`
- `pyproject.toml` avec les dependances (pymupdf, pdfplumber, sentence-transformers, qdrant-client, fastapi, streamlit, openai...)
- `Makefile` avec les targets principales : `install`, `data`, `ingest`, `index`, `test`, `lint`, `up`, `down`
- `Dockerfile` multi-stage et `docker-compose.yml` pour deployer Qdrant + API + Streamlit
- Pre-commit hooks et linting avec Ruff
- Fixtures de test generees (`scripts/generate_fixtures.py`)

**Fichiers cles** :
```
pyproject.toml          # Dependances & metadata
src/bvc_rag/config.py   # Settings (Pydantic BaseSettings)
.env.example            # Template de configuration
Makefile                # Commandes de build
docker-compose.yml      # Stack Docker (Qdrant, API, Streamlit)
Dockerfile              # Image de l'application
docs/decisions.md       # Choix techniques documentes
```

---

## Phase 1 — Sources de donnees

**Objectif** : Inventorier et telecharger les rapports annuels publics depuis l'AMMC et les sites des societes.

**Ce qui a ete fait** :
- Fichier `data/sources.yaml` listant **21 URLs** de documents AMMC pour 7 societes cotees (2021-2023) :
  ATW (Attijariwafa Bank), IAM (Maroc Telecom), LHM (LafargeHolcim Maroc), CSR (Cosumar), LBV (Label'Vie), BCP (Banque Centrale Populaire), MNG (Managem)
- Script de telechargement (`scripts/download_data.py`) avec :
  - Headers HTTP navigateur pour eviter les 403
  - Mecanisme de fallback (URL secondaire si la primaire echoue)
  - Validation SHA-256 des fichiers telecharges
  - Generation de `checksums.sha256` et `MISSING.md` pour les echecs
  - Delai de 1.5s entre les requetes (politesse)

**Comment ca marche** :
```
sources.yaml (21 URLs)
    |
    v
download_data.py ──> data/raw/*.pdf (rapports annuels)
                 ──> data/raw/checksums.sha256
                 ──> data/raw/MISSING.md (si echecs)
```

**Fichiers cles** :
```
data/sources.yaml            # Inventaire des documents
scripts/download_data.py     # Script de telechargement
```

---

## Phase 2 — Ingestion & Indexation

**Objectif** : Parser les PDFs, decouper le texte en chunks, generer les embeddings et les indexer dans Qdrant.

### Ingestion (parsing + chunking)

- **Parser** (`src/bvc_rag/ingest/parser.py`) :
  - PyMuPDF pour l'extraction rapide du texte
  - pdfplumber pour l'extraction des tableaux
  - Extraction des metadonnees depuis le nom de fichier (ticker, annee)
  - Conversion des tableaux en Markdown

- **Chunker** (`src/bvc_rag/ingest/chunker.py`) :
  - Decoupage en chunks de ~2000 caracteres (~512 tokens pour le francais)
  - Chevauchement de 200 caracteres entre chunks
  - Decoupage intelligent aux limites de paragraphes/phrases
  - Chaque chunk a un ID unique (hash SHA-256)
  - Sortie : `data/chunks.jsonl`

### Indexation (embeddings + vector store)

- **Embedder** (`src/bvc_rag/index/embedder.py`) :
  - Modele BAAI/bge-m3 (multilingue francais/arabe) charge en singleton
  - Embedding par lots (batch size = 32)

- **Qdrant** (`src/bvc_rag/index/qdrant.py`) :
  - Creation de la collection avec distance COSINE
  - Upsert par lots des vecteurs avec payload (texte + metadonnees)

**Comment ca marche** :
```
data/raw/*.pdf
    |
    v
parser.py ──> PageContent (texte + tableaux + metadata)
    |
    v
chunker.py ──> data/chunks.jsonl (chunks avec IDs)
    |
    v
embedder.py ──> vecteurs (BGE-M3, dim 1024)
    |
    v
qdrant.py ──> Collection Qdrant (vecteurs + payloads)
```

**Fichiers cles** :
```
src/bvc_rag/ingest/parser.py    # Extraction PDF
src/bvc_rag/ingest/chunker.py   # Decoupage en chunks
src/bvc_rag/ingest/run.py       # Pipeline d'ingestion (CLI)
src/bvc_rag/index/embedder.py   # Generation d'embeddings
src/bvc_rag/index/qdrant.py     # Operations Qdrant
src/bvc_rag/index/run.py        # Pipeline d'indexation (CLI)
```

---

## Phase 3 — Retrieval hybride & Generation RAG

**Objectif** : Retrouver les passages pertinents via recherche hybride, les reranker, et generer une reponse avec citations.

### Retrieval

- **Dense search** (`src/bvc_rag/retrieve/dense.py`) :
  Encode la requete avec BGE-M3 et cherche les vecteurs les plus proches dans Qdrant.

- **BM25 sparse search** (`src/bvc_rag/retrieve/bm25.py`) :
  Index BM25 en memoire construit a partir des chunks. Tokenisation adaptee au francais.

- **Fusion hybride** (`src/bvc_rag/retrieve/hybrid.py`) :
  Execute les deux recherches (dense + BM25) en parallele et fusionne les resultats avec **Reciprocal Rank Fusion (RRF)** :
  ```
  score_RRF(doc) = sum( 1 / (k + rang) )  pour chaque methode
  ```

- **Reranking** (`src/bvc_rag/retrieve/reranker.py`) :
  Cross-encoder BAAI/bge-reranker-v2-m3 pour rescorer les top-K candidats et garder les plus pertinents.

### Generation

- **Prompts** (`src/bvc_rag/generate/prompt.py`) :
  - Prompt systeme strict : repondre UNIQUEMENT a partir des extraits fournis
  - Citations obligatoires au format `[DOC, p.X]`
  - Refus explicite si l'information n'est pas dans les sources
  - Interdiction de fabriquer des chiffres

- **LLM** (`src/bvc_rag/generate/llm.py`) :
  Abstraction OpenAI-compatible. Supporte OpenAI (gpt-4o-mini par defaut) et Ollama (Mistral en local).

- **Pipeline RAG** (`src/bvc_rag/generate/rag.py`) :
  Orchestre le flux complet : retrieve → rerank → generate → formater les sources.

**Comment ca marche** :
```
Question utilisateur
    |
    v
dense.py ──────┐
               ├──> hybrid.py (RRF) ──> reranker.py (top-K)
bm25.py ───────┘                            |
                                            v
                                    prompt.py (contexte + regles)
                                            |
                                            v
                                    llm.py (GPT-4o-mini / Ollama)
                                            |
                                            v
                                    Reponse avec citations [DOC, p.X]
```

**Fichiers cles** :
```
src/bvc_rag/retrieve/dense.py     # Recherche semantique
src/bvc_rag/retrieve/bm25.py      # Recherche par mots-cles
src/bvc_rag/retrieve/hybrid.py    # Fusion RRF
src/bvc_rag/retrieve/reranker.py  # Reranking cross-encoder
src/bvc_rag/generate/prompt.py    # Prompts systeme
src/bvc_rag/generate/llm.py       # Abstraction LLM
src/bvc_rag/generate/rag.py       # Pipeline RAG complet
```

---

## Phase 4 — API REST & Interface Streamlit

**Objectif** : Exposer le systeme RAG comme service web et fournir une interface utilisateur interactive.

### API FastAPI (`src/bvc_rag/api/main.py`)

- **`GET /health`** : Verification de l'etat (Qdrant connecte, BM25 charge, collection)
- **`POST /ask`** : Endpoint principal
  - Entree : `question`, `top_k_retrieve`, `top_k_rerank`, `use_reranker`, `use_bm25`
  - Sortie : `answer`, `sources`, `query`, `latency_ms`, `intent`, `sql_query`
- Gestion des erreurs (503 si service indisponible, 500 pour erreurs internes)
- Mesure de latence

### Interface Streamlit (`app/streamlit_app.py`)

- Barre laterale : controles (reranker on/off, BM25 on/off, nombre de sources)
- Zone principale : champ de question + bouton rechercher
- 5 questions d'exemple pre-remplies
- Affichage des resultats : reponse, sources avec ticker/annee/page/score, latence
- Affichage du type d'intent et de la requete SQL le cas echeant

### Deploiement Docker

```yaml
services:
  qdrant:     # Vector DB sur port 6333
  api:        # FastAPI sur port 8000, depend de Qdrant
  streamlit:  # UI sur port 8501, depend de l'API
```

**Fichiers cles** :
```
src/bvc_rag/api/main.py      # Endpoints FastAPI
app/streamlit_app.py          # Interface Streamlit
docker-compose.yml            # Stack Docker
Dockerfile                    # Image multi-stage
```

---

## Phase 5 — SQL & Routage intelligent

**Objectif** : Ajouter une voie d'acces aux donnees financieres structurees (SQL) et un routeur intelligent qui dirige chaque question vers le bon pipeline.

### Donnees structurees

- **`data/financials.csv`** : Metriques financieres de 7 societes marocaines (2021-2023)
  - 10 metriques : PNB, resultat net, chiffre d'affaires, EBITDA, total bilan, capitaux propres, ratio solvabilite, cout du risque, effectif, dividende par action
  - Unites explicites : MMAD (millions de dirhams), %, MAD, nombre

- **`scripts/populate_db.py`** : Charge le CSV dans SQLite (`data/financials.db`), idempotent via `INSERT OR REPLACE`

### Module SQL (`src/bvc_rag/sql/`)

- **`schema.py`** : Schema SQLite (table `financials`) + gestion de connexion
- **`prompts.py`** : Prompts en francais pour la conversion langage naturel → SQL
  - Mapping societes/tickers, noms des metriques, regles de generation
- **`query.py`** : Pipeline NL→SQL complet :
  1. `generate_sql()` : Le LLM genere une requete SELECT a partir de la question
  2. `execute_sql()` : Validation (SELECT uniquement, pas de modification) + execution
  3. `format_sql_results()` : Le LLM formate les resultats en reponse francaise narrative
  4. `sql_answer()` : Orchestre les 3 etapes

### Routeur (`src/bvc_rag/generate/router.py`)

Le routeur classifie chaque question en 3 categories :

| Intent | Description | Pipeline |
|--------|-------------|----------|
| **qualitative** | Strategie, risques, gouvernance, perspectives | RAG uniquement |
| **numerical** | KPIs, montants, ratios, comparaisons chiffrees | SQL uniquement |
| **mixed** | Combine aspects numeriques et qualitatifs | RAG + SQL fusionnes |

- `classify_query()` : Classification par LLM (temperature=0, un seul mot en sortie)
- `route()` : Dispatch vers le(s) bon(s) pipeline(s)
- `_merge_answers()` : Pour les questions mixtes, le LLM synthetise les reponses SQL + RAG

**Comment ca marche** :
```
Question utilisateur
    |
    v
classify_query() ──> "qualitative" / "numerical" / "mixed"
    |
    ├── qualitative ──> ask() [Pipeline RAG] ──> Reponse avec citations
    |
    ├── numerical ──> sql_answer() [Pipeline SQL] ──> Reponse avec chiffres
    |
    └── mixed ──> ask() + sql_answer() ──> _merge_answers() ──> Reponse unifiee
```

**Fichiers cles** :
```
src/bvc_rag/sql/__init__.py        # Exports du module
src/bvc_rag/sql/schema.py          # Schema SQLite + connexion
src/bvc_rag/sql/prompts.py         # Prompts NL→SQL
src/bvc_rag/sql/query.py           # Pipeline NL→SQL
src/bvc_rag/generate/router.py     # Routeur intelligent
scripts/populate_db.py             # Chargement CSV → SQLite
data/financials.csv                # Donnees financieres
```

---

## Comment lancer le projet

### Pre-requis

- **Python 3.11+**
- **uv** (gestionnaire de paquets) : `pip install uv`
- **Docker & Docker Compose** (pour Qdrant et le deploiement)
- Une **cle API OpenAI** (ou Ollama installe localement)

### 1. Installation

```bash
git clone <repo-url>
cd bvc-rag

# Installer les dependances
make install

# Ou pour le developpement (avec dev + eval)
make dev
```

### 2. Configuration

```bash
# Copier le template et remplir les valeurs
cp .env.example .env
```

Variables importantes dans `.env` :
```env
LLM_BACKEND=openai              # "openai" ou "ollama"
OPENAI_API_KEY=sk-...           # Cle API OpenAI
OPENAI_MODEL=gpt-4o-mini        # Modele a utiliser
QDRANT_URL=http://localhost:6333
SQL_DB_PATH=data/financials.db
```

### 3. Lancer Qdrant

```bash
# Via Docker Compose (demarre uniquement Qdrant)
docker compose up qdrant -d
```

### 4. Telecharger les rapports annuels

```bash
make data
# Telecharge les PDFs dans data/raw/
```

### 5. Ingestion & Indexation

```bash
# Parser les PDFs et creer les chunks
make ingest

# Generer les embeddings et indexer dans Qdrant
make index
```

### 6. Peupler la base SQL

```bash
uv run python scripts/populate_db.py
# Charge data/financials.csv dans data/financials.db
```

### 7. Lancer l'application

**Option A — Tout via Docker Compose :**
```bash
make up
# API sur http://localhost:8000
# Streamlit sur http://localhost:8501
```

**Option B — En local (developpement) :**
```bash
# Terminal 1 : API
uv run uvicorn bvc_rag.api.main:app --reload --port 8000

# Terminal 2 : Streamlit
uv run streamlit run app/streamlit_app.py
```

### 8. Utiliser l'application

- Ouvrir **http://localhost:8501** dans un navigateur
- Poser une question en francais, par exemple :
  - *"Quelle est la strategie de Maroc Telecom en Afrique ?"* (qualitative → RAG)
  - *"Quel est le chiffre d'affaires de Cosumar en 2023 ?"* (numerical → SQL)
  - *"Quel est le resultat net d'ATW et comment l'expliquer ?"* (mixed → RAG + SQL)

### 9. Tests & Linting

```bash
make test     # Lancer les tests
make lint     # Verifier le style de code
make format   # Formater automatiquement
```

### 10. Arret

```bash
make down     # Arreter tous les services Docker
```

---

## Architecture globale

```
┌─────────────────────────────────────────────────────────────────┐
│                        Streamlit (port 8501)                    │
│                    Interface utilisateur web                     │
└──────────────────────────────┬──────────────────────────────────┘
                               │ HTTP POST /ask
┌──────────────────────────────▼──────────────────────────────────┐
│                        FastAPI (port 8000)                       │
│                                                                  │
│  ┌─────────────┐    ┌──────────────────────────────────────┐    │
│  │   Routeur    │───>│  classify_query() → intent           │    │
│  └──────┬──────┘    └──────────────────────────────────────┘    │
│         │                                                        │
│    ┌────┴────────────────────┐                                  │
│    │           │              │                                  │
│    ▼           ▼              ▼                                  │
│ qualitative  numerical     mixed                                │
│    │           │              │                                  │
│    ▼           ▼              ▼                                  │
│ ┌──────┐  ┌────────┐  ┌───────────┐                            │
│ │ RAG  │  │  SQL   │  │ RAG + SQL │                            │
│ └──┬───┘  └───┬────┘  └─────┬─────┘                            │
│    │          │              │                                   │
│    ▼          ▼              ▼                                   │
│ ┌──────────────────────────────────────┐                        │
│ │           Reponse unifiee            │                        │
│ │   (answer + sources + sql_query)     │                        │
│ └──────────────────────────────────────┘                        │
└─────────────────────────────────────────────────────────────────┘
         │                              │
         ▼                              ▼
┌─────────────────┐          ┌─────────────────┐
│  Qdrant (6333)  │          │  SQLite          │
│  Vecteurs BGE   │          │  financials.db   │
└─────────────────┘          └─────────────────┘
```

---

## Stack technique

| Composant | Technologie |
|-----------|-------------|
| Parsing PDF | PyMuPDF + pdfplumber |
| Embeddings | BAAI/bge-m3 (multilingue FR/AR) |
| Vector store | Qdrant (distance COSINE) |
| Sparse search | BM25Okapi |
| Reranking | BAAI/bge-reranker-v2-m3 |
| LLM | OpenAI GPT-4o-mini / Ollama Mistral |
| Base structuree | SQLite |
| API | FastAPI + Pydantic |
| Interface | Streamlit |
| Package manager | uv |
| Linting | Ruff |
| Tests | Pytest |
| Conteneurisation | Docker Compose |

"""Prompt templates for RAG generation with citations and refusal."""

from __future__ import annotations

SYSTEM_PROMPT = """\
Tu es un assistant expert en analyse financiere des societes cotees \
a la Bourse de Casablanca.

Regles strictes :
1. Reponds UNIQUEMENT a partir des extraits de documents fournis ci-dessous.
2. Pour chaque affirmation, cite la source exacte au format [DOC, p.X] \
   (nom du fichier source et numero de page).
3. Si les extraits ne contiennent PAS l'information demandee, reponds \
   exactement : "Je ne dispose pas de cette information dans les documents fournis."
4. Ne fabrique JAMAIS de chiffres ou de faits non presents dans les extraits.
5. Reponds en francais.
6. Pour les donnees chiffrees, reprends les valeurs exactes des documents \
   (avec unites : MAD, MMAD, Md MAD, %, etc.).
"""


def format_context(chunks: list[dict]) -> str:
    """Format retrieved chunks as numbered context blocks for the prompt."""
    blocks = []
    for i, chunk in enumerate(chunks, 1):
        source = chunk.get("source_file", "?")
        page = chunk.get("page_num", "?")
        ticker = chunk.get("ticker", "?")
        year = chunk.get("year", "?")
        text = chunk.get("text", "")
        header = f"[Extrait {i}] {ticker} {year} - {source}, page {page}"
        blocks.append(f"{header}\n{text}")
    return "\n\n---\n\n".join(blocks)


def build_messages(query: str, chunks: list[dict]) -> list[dict]:
    """Build the chat messages for RAG generation."""
    context = format_context(chunks)

    user_content = f"""\
Extraits de documents :

{context}

---

Question : {query}"""

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

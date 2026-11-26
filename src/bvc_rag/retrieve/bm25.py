"""BM25 sparse retrieval over a JSONL chunk corpus."""

from __future__ import annotations

import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi


def _tokenize(text: str) -> list[str]:
    """Simple whitespace + lowercased tokenization for French text."""
    text = text.lower()
    tokens = re.findall(r"\w+", text, re.UNICODE)
    return tokens


class BM25Index:
    """In-memory BM25 index built from chunks."""

    def __init__(self, chunks: list[dict]) -> None:
        self._chunks = chunks
        corpus = [_tokenize(c["text"]) for c in chunks]
        self._bm25 = BM25Okapi(corpus)

    @classmethod
    def from_jsonl(cls, path: Path) -> BM25Index:
        """Load chunks from JSONL and build a BM25 index."""
        chunks = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    chunks.append(json.loads(line))
        return cls(chunks)

    def search(self, query: str, top_k: int = 20) -> list[dict]:
        """Return top-k chunks ranked by BM25 score."""
        tokens = _tokenize(query)
        scores = self._bm25.get_scores(tokens)

        # Get top-k indices
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

        results = []
        for idx in ranked:
            if scores[idx] > 0:
                chunk = {**self._chunks[idx], "bm25_score": float(scores[idx])}
                results.append(chunk)
        return results

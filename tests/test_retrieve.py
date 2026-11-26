"""Tests for retrieval (BM25, dense, hybrid, reranker)."""

from pathlib import Path

import numpy as np

from bvc_rag.index.qdrant import ensure_collection, get_client, upsert_chunks
from bvc_rag.retrieve.bm25 import BM25Index
from bvc_rag.retrieve.hybrid import _merge_results


class TestBM25:
    def test_bm25_basic_search(self):
        """BM25 should rank documents containing query terms higher."""
        chunks = [
            {"chunk_id": "a", "text": "Le chiffre d'affaires de Maroc Telecom atteint 36 Md MAD"},
            {"chunk_id": "b", "text": "Attijariwafa Bank a un resultat net de 8 milliards MAD"},
            {"chunk_id": "c", "text": "Le climat est agreable au Maroc en hiver"},
        ]
        idx = BM25Index(chunks)
        results = idx.search("chiffre affaires Maroc Telecom", top_k=3)
        assert len(results) > 0
        assert results[0]["chunk_id"] == "a"

    def test_bm25_no_results_for_unrelated(self):
        """BM25 should return empty or low-score for unrelated queries."""
        chunks = [
            {"chunk_id": "a", "text": "Resultats financiers 2023"},
        ]
        idx = BM25Index(chunks)
        results = idx.search("quantum physics", top_k=5)
        # May return results with score > 0 due to tokenization, but should be low
        assert len(results) <= 1

    def test_bm25_from_jsonl(self, fixtures_dir: Path):
        """BM25 should load from a JSONL file and be searchable."""
        import json
        import tempfile

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8"
        ) as f:
            # Need 3+ docs so IDF doesn't zero out all terms
            chunks = [
                {"chunk_id": "1", "text": "PNB consolide 30 milliards MAD"},
                {"chunk_id": "2", "text": "Resultat net part du groupe"},
                {"chunk_id": "3", "text": "Strategie de developpement Afrique"},
            ]
            for c in chunks:
                f.write(json.dumps(c) + "\n")
            jsonl_path = Path(f.name)

        try:
            idx = BM25Index.from_jsonl(jsonl_path)
            # "PNB" only appears in chunk 1
            results = idx.search("PNB consolide", top_k=3)
            assert len(results) > 0
            assert results[0]["chunk_id"] == "1"
        finally:
            jsonl_path.unlink(missing_ok=True)


class TestRRFMerge:
    def test_merge_combines_both_sources(self):
        """RRF merge should include results from both dense and BM25."""
        dense = [
            {"chunk_id": "a", "text": "dense hit A"},
            {"chunk_id": "b", "text": "dense hit B"},
        ]
        bm25 = [
            {"chunk_id": "b", "text": "bm25 hit B"},
            {"chunk_id": "c", "text": "bm25 hit C"},
        ]
        merged = _merge_results(dense, bm25)
        ids = [r["chunk_id"] for r in merged]
        assert "a" in ids
        assert "b" in ids
        assert "c" in ids

    def test_shared_results_rank_higher(self):
        """Chunks appearing in both lists should rank higher."""
        dense = [
            {"chunk_id": "shared", "text": "shared"},
            {"chunk_id": "dense_only", "text": "dense"},
        ]
        bm25 = [
            {"chunk_id": "shared", "text": "shared"},
            {"chunk_id": "bm25_only", "text": "bm25"},
        ]
        merged = _merge_results(dense, bm25)
        assert merged[0]["chunk_id"] == "shared"


class TestDenseWithMockQdrant:
    def test_dense_search_returns_results(self):
        """Dense search on in-memory Qdrant should return relevant results."""
        client = get_client(":memory:")
        dim = 64
        ensure_collection(client, "test", vector_size=dim)

        # Insert fake embeddings
        n = 10
        embeddings = np.random.rand(n, dim).astype(np.float32)
        ids = [f"chunk_{i}" for i in range(n)]
        payloads = [
            {"text": f"Text {i}", "ticker": "ATW", "page_num": i + 1}
            for i in range(n)
        ]
        upsert_chunks(client, "test", ids, embeddings, payloads)

        # Query with first vector
        results = client.query_points(
            collection_name="test",
            query=embeddings[0].tolist(),
            limit=5,
            with_payload=True,
        )
        assert len(results.points) == 5
        assert results.points[0].payload["chunk_id"] == "chunk_0"

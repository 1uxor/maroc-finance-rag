"""Tests for the indexation module (Qdrant operations)."""

import numpy as np

from bvc_rag.index.qdrant import ensure_collection, get_client, upsert_chunks


class TestQdrant:
    def test_create_collection_in_memory(self):
        """Should create a collection in in-memory Qdrant."""
        client = get_client(":memory:")
        ensure_collection(client, "test_col", vector_size=128)
        assert client.collection_exists("test_col")

    def test_recreate_collection(self):
        """Recreate flag should delete and recreate the collection."""
        client = get_client(":memory:")
        ensure_collection(client, "test_col", vector_size=128)
        # Insert a point
        upsert_chunks(
            client, "test_col",
            chunk_ids=["a"],
            embeddings=np.random.rand(1, 128).astype(np.float32),
            payloads=[{"text": "hello"}],
        )
        info = client.get_collection("test_col")
        assert info.points_count == 1

        # Recreate
        ensure_collection(client, "test_col", vector_size=128, recreate=True)
        info = client.get_collection("test_col")
        assert info.points_count == 0

    def test_upsert_and_search(self):
        """Upsert chunks and verify search returns them."""
        client = get_client(":memory:")
        dim = 64
        ensure_collection(client, "test_col", vector_size=dim)

        # Create 5 fake chunks
        n = 5
        ids = [f"chunk_{i}" for i in range(n)]
        embeddings = np.random.rand(n, dim).astype(np.float32)
        payloads = [
            {"text": f"Text {i}", "ticker": "ATW", "page_num": i + 1}
            for i in range(n)
        ]

        count = upsert_chunks(client, "test_col", ids, embeddings, payloads)
        assert count == n

        # Search with the first vector
        results = client.query_points(
            collection_name="test_col",
            query=embeddings[0].tolist(),
            limit=3,
        )
        assert len(results.points) == 3
        # First result should be the vector itself (cosine similarity ~1)
        assert results.points[0].payload["chunk_id"] == "chunk_0"

    def test_payload_contains_metadata(self):
        """Payloads should include both text and metadata."""
        client = get_client(":memory:")
        dim = 32
        ensure_collection(client, "test_col", vector_size=dim)

        upsert_chunks(
            client, "test_col",
            chunk_ids=["c1"],
            embeddings=np.random.rand(1, dim).astype(np.float32),
            payloads=[{"text": "content", "ticker": "IAM", "year": 2023}],
        )

        results = client.query_points(
            collection_name="test_col",
            query=np.random.rand(dim).tolist(),
            limit=1,
        )
        payload = results.points[0].payload
        assert payload["text"] == "content"
        assert payload["ticker"] == "IAM"
        assert payload["year"] == 2023
        assert payload["chunk_id"] == "c1"

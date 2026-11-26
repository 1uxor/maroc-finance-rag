"""Tests for the ingestion pipeline (parser + chunker)."""

from pathlib import Path

from bvc_rag.ingest.chunker import Chunk, chunk_pages
from bvc_rag.ingest.parser import PageContent, parse_pdf


class TestParser:
    def test_parse_fixture_pdf(self, fixtures_dir: Path):
        """Parse ATW fixture → 3 pages with correct metadata."""
        pages = parse_pdf(fixtures_dir / "ATW_2023_rapport_annuel.pdf")
        assert len(pages) == 3
        assert all(isinstance(p, PageContent) for p in pages)

    def test_page_metadata(self, fixtures_dir: Path):
        pages = parse_pdf(fixtures_dir / "ATW_2023_rapport_annuel.pdf")
        meta = pages[0].metadata
        assert meta["ticker"] == "ATW"
        assert meta["year"] == 2023
        assert meta["page_num"] == 1
        assert meta["source_file"] == "ATW_2023_rapport_annuel.pdf"

    def test_text_extraction(self, fixtures_dir: Path):
        pages = parse_pdf(fixtures_dir / "ATW_2023_rapport_annuel.pdf")
        text = pages[0].text
        assert "30,2 milliards MAD" in text

    def test_all_fixtures_parseable(self, fixtures_dir: Path):
        """All 3 fixture PDFs should parse without errors."""
        for pdf in sorted(fixtures_dir.glob("*.pdf")):
            pages = parse_pdf(pdf)
            assert len(pages) > 0, f"No pages extracted from {pdf.name}"
            assert all(p.text.strip() for p in pages), f"Empty page in {pdf.name}"


class TestChunker:
    def test_basic_chunking(self, fixtures_dir: Path):
        """Fixture PDFs should produce non-empty chunks."""
        pages = parse_pdf(fixtures_dir / "ATW_2023_rapport_annuel.pdf")
        chunks = chunk_pages(pages)
        assert len(chunks) > 0
        assert all(isinstance(c, Chunk) for c in chunks)

    def test_chunk_metadata_propagated(self, fixtures_dir: Path):
        pages = parse_pdf(fixtures_dir / "ATW_2023_rapport_annuel.pdf")
        chunks = chunk_pages(pages)
        for chunk in chunks:
            assert chunk.metadata["ticker"] == "ATW"
            assert chunk.metadata["year"] == 2023
            assert "page_num" in chunk.metadata
            assert "chunk_type" in chunk.metadata

    def test_chunk_ids_unique(self, fixtures_dir: Path):
        pages = parse_pdf(fixtures_dir / "ATW_2023_rapport_annuel.pdf")
        chunks = chunk_pages(pages)
        ids = [c.chunk_id for c in chunks]
        assert len(ids) == len(set(ids)), "Chunk IDs must be unique"

    def test_chunk_size_respected(self, fixtures_dir: Path):
        """Chunks should not be much larger than chunk_size."""
        pages = parse_pdf(fixtures_dir / "IAM_2023_rapport_annuel.pdf")
        chunks = chunk_pages(pages, chunk_size=500, chunk_overlap=50)
        for chunk in chunks:
            # Allow 20% overflow for boundary splitting
            assert len(chunk.text) < 700, (
                f"Chunk too large: {len(chunk.text)} chars"
            )

    def test_small_text_not_split(self):
        """A short page should produce exactly one chunk."""
        page = PageContent(
            text="Ceci est un texte court.",
            tables=[],
            metadata={"source_file": "test.pdf", "page_num": 1},
        )
        chunks = chunk_pages([page])
        assert len(chunks) == 1
        assert chunks[0].text == "Ceci est un texte court."

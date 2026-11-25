"""Shared test fixtures."""

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    """Return the path to the test fixtures directory."""
    return FIXTURES_DIR


@pytest.fixture
def sample_pdf(fixtures_dir: Path) -> Path:
    """Return path to a sample fixture PDF."""
    pdf = fixtures_dir / "ATW_2023_rapport_annuel.pdf"
    if not pdf.exists():
        pytest.skip("Fixture PDFs not generated. Run: python scripts/generate_fixtures.py")
    return pdf

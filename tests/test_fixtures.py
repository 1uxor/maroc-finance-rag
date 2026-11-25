"""Tests that verify fixture PDFs are valid and contain expected content."""

from pathlib import Path

import fitz  # pymupdf


def test_fixture_pdfs_exist(fixtures_dir: Path):
    """All 3 fixture PDFs should exist."""
    expected = [
        "ATW_2023_rapport_annuel.pdf",
        "IAM_2023_rapport_annuel.pdf",
        "CSR_2023_rapport_annuel.pdf",
    ]
    for name in expected:
        assert (fixtures_dir / name).exists(), f"Missing fixture: {name}"


def test_atw_fixture_content(fixtures_dir: Path):
    """ATW fixture should contain known financial figures."""
    doc = fitz.open(str(fixtures_dir / "ATW_2023_rapport_annuel.pdf"))
    text = "".join(page.get_text() for page in doc)
    doc.close()
    assert "30,2 milliards MAD" in text
    assert "8,1 milliards MAD" in text
    assert "720 milliards MAD" in text


def test_iam_fixture_content(fixtures_dir: Path):
    """IAM fixture should contain known financial figures."""
    doc = fitz.open(str(fixtures_dir / "IAM_2023_rapport_annuel.pdf"))
    text = "".join(page.get_text() for page in doc)
    doc.close()
    assert "36,8 milliards MAD" in text
    assert "77 millions" in text


def test_csr_fixture_content(fixtures_dir: Path):
    """CSR fixture should contain known financial figures."""
    doc = fitz.open(str(fixtures_dir / "CSR_2023_rapport_annuel.pdf"))
    text = "".join(page.get_text() for page in doc)
    doc.close()
    assert "9,8 milliards MAD" in text
    assert "1,2 milliard MAD" in text

"""PDF parsing: extract text and tables page-by-page."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber
import pymupdf


@dataclass
class PageContent:
    """Extracted content from a single PDF page."""

    text: str
    tables: list[list[list[str]]]  # list of tables, each table = list of rows
    metadata: dict = field(default_factory=dict)


def _parse_filename(filename: str) -> dict:
    """Extract company ticker and year from filename like ATW_2023_rapport_annuel.pdf."""
    m = re.match(r"^([A-Z]+)_(\d{4})_", filename)
    if m:
        return {"ticker": m.group(1), "year": int(m.group(2))}
    return {}


def _clean_text(text: str) -> str:
    """Normalize whitespace in extracted text."""
    # Collapse multiple blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Remove trailing spaces on each line
    text = re.sub(r" +\n", "\n", text)
    return text.strip()


def _table_to_markdown(table: list[list[str]]) -> str:
    """Convert a table (list of rows) to markdown format."""
    if not table or not table[0]:
        return ""
    # Clean cells
    rows = []
    for row in table:
        rows.append([str(cell).strip() if cell else "" for cell in row])

    # Build markdown
    lines = []
    header = rows[0]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join("---" for _ in header) + " |")
    for row in rows[1:]:
        # Pad row to header length
        padded = row + [""] * (len(header) - len(row))
        lines.append("| " + " | ".join(padded[: len(header)]) + " |")
    return "\n".join(lines)


def parse_pdf(pdf_path: Path) -> list[PageContent]:
    """Extract text and tables from a PDF, one PageContent per page.

    Uses PyMuPDF for text (fast, good quality) and pdfplumber for tables.
    """
    pdf_path = Path(pdf_path)
    file_meta = _parse_filename(pdf_path.name)

    pages: list[PageContent] = []

    # Extract text with PyMuPDF
    mu_doc = pymupdf.open(str(pdf_path))
    page_texts = [_clean_text(page.get_text()) for page in mu_doc]
    num_pages = mu_doc.page_count
    mu_doc.close()

    # Extract tables with pdfplumber
    page_tables: dict[int, list[list[list[str]]]] = {}
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            for i, page in enumerate(pdf.pages):
                tables = page.extract_tables()
                if tables:
                    page_tables[i] = tables
    except Exception:
        # pdfplumber can fail on some PDFs — text extraction still works
        pass

    for i in range(num_pages):
        text = page_texts[i] if i < len(page_texts) else ""
        tables = page_tables.get(i, [])
        meta = {
            **file_meta,
            "source_file": pdf_path.name,
            "page_num": i + 1,  # 1-indexed
            "total_pages": num_pages,
        }
        pages.append(PageContent(text=text, tables=tables, metadata=meta))

    return pages


def tables_as_markdown(page: PageContent) -> list[str]:
    """Convert all tables in a page to markdown strings."""
    result = []
    for table in page.tables:
        md = _table_to_markdown(table)
        if md:
            result.append(md)
    return result

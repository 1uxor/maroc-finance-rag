"""SQLite database: schema creation and connection."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from bvc_rag.config import get_settings


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Return a SQLite connection. Creates the DB file if needed."""
    path = db_path or get_settings().sql_db_path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create the financials table if it doesn't exist."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS financials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            company_name TEXT NOT NULL,
            year INTEGER NOT NULL,
            metric TEXT NOT NULL,
            value REAL,
            unit TEXT DEFAULT 'MMAD',
            UNIQUE(ticker, year, metric)
        )
        """
    )
    conn.commit()

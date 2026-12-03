"""Populate SQLite financials DB from CSV."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

# Allow running as script from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from bvc_rag.sql.schema import get_connection, init_db


def populate(csv_path: str = "data/financials.csv", db_path: str | None = None):
    """Read CSV and insert rows into the financials table."""
    conn = get_connection(db_path)
    init_db(conn)

    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            conn.execute(
                "INSERT OR REPLACE INTO financials "
                "(ticker, company_name, year, metric, value, unit) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    row["ticker"],
                    row["company_name"],
                    int(row["year"]),
                    row["metric"],
                    float(row["value"]),
                    row["unit"],
                ),
            )

    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM financials").fetchone()[0]
    print(f"Loaded {count} rows into {conn}")
    conn.close()


if __name__ == "__main__":
    populate()

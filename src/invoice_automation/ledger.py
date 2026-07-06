"""Idempotent DuckDB ledger.

Re-processing the same invoice must not double-book it, so writes upsert on
``invoice_number``. Line items are stored as JSON alongside the header.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from . import config
from .schemas import Invoice

_SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    invoice_number TEXT PRIMARY KEY,
    vendor TEXT,
    invoice_date DATE,
    currency TEXT,
    subtotal DECIMAL(12,2),
    tax DECIMAL(12,2),
    total DECIMAL(12,2),
    line_items JSON,
    source_file TEXT,
    extraction_mode TEXT
);
"""


class Ledger:
    def __init__(self, db_path: Path | None = None):
        self.db_path = Path(db_path or config.LEDGER_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with duckdb.connect(str(self.db_path)) as con:
            con.execute(_SCHEMA)

    def upsert(self, inv: Invoice, source_file: str, extraction_mode: str) -> None:
        items = json.dumps([li.model_dump(mode="json") for li in inv.line_items])
        with duckdb.connect(str(self.db_path)) as con:
            con.execute(
                """
                INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT (invoice_number) DO UPDATE SET
                    vendor=excluded.vendor, invoice_date=excluded.invoice_date,
                    currency=excluded.currency, subtotal=excluded.subtotal,
                    tax=excluded.tax, total=excluded.total,
                    line_items=excluded.line_items, source_file=excluded.source_file,
                    extraction_mode=excluded.extraction_mode
                """,
                [
                    inv.invoice_number,
                    inv.vendor,
                    inv.invoice_date,
                    inv.currency,
                    inv.subtotal,
                    inv.tax,
                    inv.total,
                    items,
                    source_file,
                    extraction_mode,
                ],
            )

    def count(self) -> int:
        with duckdb.connect(str(self.db_path)) as con:
            return con.execute("SELECT count(*) FROM invoices").fetchone()[0]

    def total_value(self) -> float:
        with duckdb.connect(str(self.db_path)) as con:
            return float(con.execute("SELECT coalesce(sum(total),0) FROM invoices").fetchone()[0])

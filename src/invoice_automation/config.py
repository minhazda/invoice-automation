"""Paths and environment configuration."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # dotenv is optional
    pass

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"
INBOX = DATA / "inbox"
PROCESSED = DATA / "processed"
EXCEPTIONS = DATA / "exceptions"
LEDGER_DB = DATA / "ledger.duckdb"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
EXTRACTION_MODE = os.environ.get("EXTRACTION_MODE", "auto").strip().lower()


def ensure_dirs() -> None:
    for d in (INBOX, PROCESSED, EXCEPTIONS):
        d.mkdir(parents=True, exist_ok=True)

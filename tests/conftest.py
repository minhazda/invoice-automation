import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture()
def tmp_data(tmp_path, monkeypatch):
    """Point every pipeline path at an isolated temp tree."""
    from invoice_automation import config

    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(config, "INBOX", tmp_path / "inbox")
    monkeypatch.setattr(config, "PROCESSED", tmp_path / "processed")
    monkeypatch.setattr(config, "EXCEPTIONS", tmp_path / "exceptions")
    monkeypatch.setattr(config, "LEDGER_DB", tmp_path / "ledger.duckdb")
    # Force the free deterministic path regardless of local .env.
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config, "EXTRACTION_MODE", "deterministic")
    return tmp_path

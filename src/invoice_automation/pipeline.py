"""Orchestration: inbox -> OCR -> extract -> validate -> ledger | exception queue.

One document per invoice stem (PDF preferred, text sidecar otherwise). Clean
invoices are upserted to the ledger and archived to ``processed/``; anything
that fails validation is written to ``exceptions/`` as JSON for human review
and archived too. Idempotent: the ledger upsert makes re-runs safe.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import config, extract, ocr
from .ledger import Ledger
from .schemas import ProcessResult, Severity
from .validate import validate


def _documents(inbox: Path) -> list[Path]:
    """One path per invoice stem — prefer the PDF, fall back to the .txt."""
    stems: dict[str, Path] = {}
    for p in sorted(inbox.iterdir()):
        if p.name.endswith(".truth.json"):
            continue
        if p.suffix.lower() not in (".pdf", ".txt"):
            continue
        stem = p.name[:-4]
        if stem not in stems or p.suffix.lower() == ".pdf":
            stems[stem] = p
    return list(stems.values())


def process_one(document: Path, ledger: Ledger) -> ProcessResult:
    text = ocr.read_text(document)
    raw, mode = extract.extract(text)
    result = validate(raw, source_file=document.name, extraction_mode=mode)
    if result.severity is Severity.OK and result.invoice is not None:
        ledger.upsert(result.invoice, document.name, mode)
    return result


def run(inbox: Path | None = None, archive: bool = True) -> dict:
    config.ensure_dirs()
    inbox = Path(inbox or config.INBOX)
    ledger = Ledger()
    ok = exceptions = 0

    for doc in _documents(inbox):
        result = process_one(doc, ledger)
        if result.severity is Severity.OK:
            ok += 1
            dest = config.PROCESSED
        else:
            exceptions += 1
            (config.EXCEPTIONS / f"{doc.stem}.exception.json").write_text(
                result.model_dump_json(indent=2), encoding="utf-8"
            )
            dest = config.EXCEPTIONS
        if archive:
            _archive(doc, dest)

    total = ok + exceptions
    return {
        "processed": total,
        "straight_through": ok,
        "exceptions": exceptions,
        "stp_rate": round(ok / total, 3) if total else 0.0,
        "ledger_rows": ledger.count(),
        "ledger_value": round(ledger.total_value(), 2),
    }


def _archive(document: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for sibling in document.parent.glob(document.stem + ".*"):
        target = dest / sibling.name
        if target.exists():
            target.unlink()
        shutil.move(str(sibling), str(target))


def load_exceptions() -> list[dict]:
    """Read the exception queue for the review UI."""
    out = []
    if config.EXCEPTIONS.exists():
        for p in sorted(config.EXCEPTIONS.glob("*.exception.json")):
            out.append(json.loads(p.read_text(encoding="utf-8")))
    return out

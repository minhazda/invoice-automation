"""Accuracy + throughput metrics against the generator's ground truth.

Runs extraction+validation in-memory over the inbox (no archiving) and compares
each extracted field to the ``.truth.json`` sidecar, reporting
straight-through-processing rate and per-field extraction accuracy — the two
numbers a reviewer of this project actually cares about.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import config, extract, ocr
from .schemas import Severity
from .validate import validate

_FIELDS = ["vendor", "invoice_number", "invoice_date", "total"]


def evaluate(inbox: Path | None = None) -> dict:
    inbox = Path(inbox or config.INBOX)
    total = ok = 0
    field_hits = dict.fromkeys(_FIELDS, 0)
    field_seen = dict.fromkeys(_FIELDS, 0)

    for truth_file in sorted(inbox.glob("*.truth.json")):
        truth = json.loads(truth_file.read_text(encoding="utf-8"))
        doc = truth_file.with_suffix("")  # strip .json
        doc = (
            doc.with_suffix(".pdf") if doc.with_suffix(".pdf").exists() else doc.with_suffix(".txt")
        )
        text = ocr.read_text(doc)
        raw, mode = extract.extract(text)
        result = validate(raw, source_file=doc.name, extraction_mode=mode)

        total += 1
        if result.severity is Severity.OK:
            ok += 1

        for f in _FIELDS:
            field_seen[f] += 1
            if str(raw.get(f, "")).strip() == str(truth.get(f, "")).strip():
                field_hits[f] += 1

    return {
        "documents": total,
        "straight_through": ok,
        "stp_rate": round(ok / total, 3) if total else 0.0,
        "field_accuracy": {
            f: round(field_hits[f] / field_seen[f], 3) if field_seen[f] else 0.0 for f in _FIELDS
        },
    }

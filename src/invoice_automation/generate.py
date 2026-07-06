"""Synthetic invoice generator.

For each invoice it writes three artefacts to the inbox:
  * ``<id>.pdf``        — the document the OCR path reads (skipped if reportlab
                          is unavailable; the rest of the pipeline still runs)
  * ``<id>.txt``        — a plain-text layer used when no OCR engine is present
  * ``<id>.truth.json`` — ground truth, for measuring extraction accuracy

A configurable fraction of invoices are deliberately *broken* (arithmetic that
doesn't add up, or a missing vendor) so the exception queue and the
straight-through-processing metric are exercised on realistic input.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from . import config

VENDORS = [
    "Redpanda Supplies Ltd",
    "Cloudform Materials",
    "Northgate Logistics",
    "Bay Area Steelworks",
    "Meridian Office Co",
]
ITEMS = [
    ("Steel bar 12mm", Decimal("48.50")),
    ("Cloud compute credits", Decimal("120.00")),
    ("Freight — pallet", Decimal("75.00")),
    ("A4 paper (box)", Decimal("6.25")),
    ("Welding consumables", Decimal("33.10")),
    ("Consulting hour", Decimal("95.00")),
]
TAX_RATE = Decimal("0.10")


def _money(d: Decimal) -> str:
    return f"{d.quantize(Decimal('0.01'))}"


def _build_invoice(rng: random.Random, idx: int, broken: bool) -> tuple[dict, str]:
    vendor = rng.choice(VENDORS)
    inv_no = f"INV-{2026}-{idx:04d}"
    inv_date = date(2026, 1, 1) + timedelta(days=rng.randint(0, 180))
    n_lines = rng.randint(1, 4)
    lines = []
    subtotal = Decimal("0.00")
    for _ in range(n_lines):
        desc, unit = rng.choice(ITEMS)
        qty = Decimal(rng.randint(1, 12))
        amount = (qty * unit).quantize(Decimal("0.01"))
        subtotal += amount
        lines.append(
            {
                "description": desc,
                "quantity": str(qty),
                "unit_price": _money(unit),
                "amount": _money(amount),
            }
        )
    tax = (subtotal * TAX_RATE).quantize(Decimal("0.01"))
    total = subtotal + tax

    truth = {
        "vendor": vendor,
        "invoice_number": inv_no,
        "invoice_date": inv_date.isoformat(),
        "currency": "USD",
        "line_items": lines,
        "subtotal": _money(subtotal),
        "tax": _money(tax),
        "total": _money(total),
        "_broken": broken,
    }

    if broken:
        kind = rng.choice(["math", "missing_vendor"])
        if kind == "math":
            # Total doesn't reconcile with subtotal + tax.
            truth["total"] = _money(total + Decimal("13.37"))
            truth["_break_kind"] = "math"
        else:
            truth["vendor"] = ""
            truth["_break_kind"] = "missing_vendor"

    text = _render_text(truth)
    return truth, text


def _render_text(t: dict) -> str:
    lines = [
        f"INVOICE  {t['invoice_number']}",
        f"Vendor: {t['vendor']}",
        f"Date: {t['invoice_date']}",
        f"Currency: {t['currency']}",
        "",
        "Description                     Qty   Unit      Amount",
    ]
    for li in t["line_items"]:
        d, q = f"{li['description']:<30}", f"{li['quantity']:>3}"
        row = f"{d} {q}   {li['unit_price']:>8}  {li['amount']:>8}"
        lines.append(row)
    lines += [
        "",
        f"Subtotal: {t['subtotal']}",
        f"Tax (10%): {t['tax']}",
        f"TOTAL: {t['total']}",
    ]
    return "\n".join(lines)


def _write_pdf(path: Path, text: str) -> bool:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        return False
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setFont("Courier", 10)
    y = A4[1] - 60
    for line in text.splitlines():
        c.drawString(50, y, line)
        y -= 14
    c.showPage()
    c.save()
    return True


def generate(count: int = 30, broken_rate: float = 0.2, seed: int = 7) -> dict:
    """Generate `count` invoices into the inbox. Returns a small summary."""
    config.ensure_dirs()
    rng = random.Random(seed)
    made_pdf = 0
    broken = 0
    for i in range(1, count + 1):
        is_broken = rng.random() < broken_rate
        truth, text = _build_invoice(rng, i, is_broken)
        broken += is_broken
        stem = f"INV-2026-{i:04d}"
        (config.INBOX / f"{stem}.txt").write_text(text, encoding="utf-8")
        (config.INBOX / f"{stem}.truth.json").write_text(
            json.dumps(truth, indent=2), encoding="utf-8"
        )
        if _write_pdf(config.INBOX / f"{stem}.pdf", text):
            made_pdf += 1
    return {"generated": count, "broken": broken, "pdfs": made_pdf, "inbox": str(config.INBOX)}

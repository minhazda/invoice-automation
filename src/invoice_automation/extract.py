"""Turn a document's text into a raw invoice dict.

Two interchangeable strategies behind one function:

* ``deterministic`` — a regex parser over the known invoice layout. Zero cost,
  no network, fully tested. This is the default and the fallback.
* ``llm`` — Gemini with a strict JSON instruction, for messy real-world layouts
  the regex parser can't handle.

``auto`` (the default) uses the LLM when a key is configured and silently falls
back to the deterministic parser if the call fails — the same
degrade-gracefully pattern the whole system follows.
"""

from __future__ import annotations

import json
import re

from . import config

_LINE_RE = re.compile(
    r"^(?P<desc>.+?)\s+(?P<qty>\d+)\s+(?P<unit>[\d,]+\.\d{2})\s+(?P<amount>[\d,]+\.\d{2})\s*$"
)


def extract(text: str, mode: str | None = None) -> tuple[dict, str]:
    """Return (raw_invoice_dict, mode_used)."""
    mode = (mode or config.EXTRACTION_MODE or "auto").lower()

    if mode == "deterministic":
        return _deterministic(text), "deterministic"

    if mode in ("llm", "auto") and config.GEMINI_API_KEY:
        try:
            return _llm(text), f"llm ({config.GEMINI_MODEL})"
        except Exception as exc:  # noqa: BLE001
            if mode == "llm":
                raise
            return _deterministic(text), f"deterministic (llm failed: {exc})"

    return _deterministic(text), "deterministic"


def _deterministic(text: str) -> dict:
    def find(pattern: str) -> str:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        return m.group(1).strip() if m else ""

    items = []
    for line in text.splitlines():
        m = _LINE_RE.match(line.strip())
        if m:
            items.append(
                {
                    "description": m.group("desc").strip(),
                    "quantity": m.group("qty"),
                    "unit_price": m.group("unit"),
                    "amount": m.group("amount"),
                }
            )

    # Field captures use [ \t]* rather than \s* so a blank field (e.g. an empty
    # "Vendor:" line) can't swallow the newline and grab the next line's text —
    # that produced a silent wrong-vendor extraction that slipped past validation.
    return {
        "vendor": find(r"^Vendor:[ \t]*(.+)$"),
        "invoice_number": (
            find(r"^INVOICE[ \t]+(\S+)") or find(r"Invoice(?:[ \t]*#|[ \t]*Number)?:[ \t]*(\S+)")
        ),
        "invoice_date": find(r"^Date:[ \t]*(\d{4}-\d{2}-\d{2})"),
        "currency": find(r"^Currency:[ \t]*(\w+)") or "USD",
        "line_items": items,
        "subtotal": find(r"^Subtotal:[ \t]*([\d,]+\.\d{2})"),
        "tax": find(r"^Tax[^:]*:[ \t]*([\d,]+\.\d{2})"),
        "total": find(r"^TOTAL:[ \t]*([\d,]+\.\d{2})"),
    }


_LLM_SYSTEM = (
    "Extract the invoice into strict JSON with keys: vendor, invoice_number, "
    "invoice_date (YYYY-MM-DD), currency, line_items (each: description, quantity, "
    "unit_price, amount), subtotal, tax, total. Numbers as plain strings without "
    "currency symbols. Return ONLY the JSON object, no prose, no code fences."
)


def _llm(text: str) -> dict:
    import httpx

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{config.GEMINI_MODEL}:generateContent"
    )
    body = {
        "system_instruction": {"parts": [{"text": _LLM_SYSTEM}]},
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 2048,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    r = httpx.post(url, params={"key": config.GEMINI_API_KEY}, json=body, timeout=60)
    r.raise_for_status()
    parts = r.json()["candidates"][0]["content"]["parts"]
    raw = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    return json.loads(raw)

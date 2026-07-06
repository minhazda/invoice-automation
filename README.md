# Invoice Automation — document intake with a human-in-the-loop exception queue

**Drops PDF invoices in, gets a validated ledger out. OCR → structured extraction → business-rule validation → DuckDB ledger, with anything that doesn't reconcile routed to a human-review queue instead of silently booked. The core loop is deterministic and runs at $0; an LLM is an optional accelerator the pipeline degrades past cleanly.**

This is the automation problem every back office has: documents arrive, someone keys them into a system, and the errors surface weeks later. This pipeline does the keying, checks its own arithmetic, and — crucially — knows what it *couldn't* do confidently and hands those to a person. It's built around the lesson that in automation, **a silent wrong answer is worse than a loud failure**.

```
python-3.11+ · Pydantic · DuckDB · Tesseract (optional) · Gemini (optional) · Streamlit · pytest
```

[![CI](https://github.com/minhazda/invoice-automation/actions/workflows/ci.yml/badge.svg)](https://github.com/minhazda/invoice-automation/actions/workflows/ci.yml) ![Python](https://img.shields.io/badge/python-3.11+-blue) ![Tests](https://img.shields.io/badge/tests-10%20passing-brightgreen)

![The exception queue: an invoice whose total doesn't reconcile is held for a human with the reason shown, never silently booked.](docs/exception-queue.png)

---

## Results (measured, reproducible)

From a run over 30 synthetic invoices with a 20% malformed-injection rate (`cli metrics` / `cli run`):

| Metric | Value |
|---|---|
| Documents processed | **30** |
| Straight-through (no human touch) | **22 (73.3%)** |
| Routed to exception queue | **8** — every malformed invoice caught, none booked |
| Field extraction accuracy | **100%** on vendor · invoice #, · date · total |
| Core-loop cost | **$0** — OCR fallback + deterministic parser, no API calls |
| Tests | **10 passing**, no system dependencies required |

Reproduce:

```bash
python -m invoice_automation.cli generate --count 30 --broken-rate 0.2
python -m invoice_automation.cli metrics
python -m invoice_automation.cli run
```

> The 8 exceptions aren't noise — they're the 6 arithmetic-mismatch and 2 missing-vendor invoices the generator planted. A clean run books all 30. The point of the system is that it never books the bad ones.

---

## Architecture

```mermaid
flowchart TD
    IN[inbox/<br/>PDF invoices] --> OCR[ocr.py<br/>Tesseract, else text sidecar]
    OCR --> EX[extract.py<br/>deterministic parser<br/>or Gemini JSON]
    EX --> VAL[validate.py<br/>Pydantic shape<br/>+ arithmetic reconciliation]
    VAL -->|reconciles| LED[(DuckDB ledger<br/>idempotent upsert)]
    VAL -->|fails| Q[exceptions/<br/>JSON + reason]
    Q --> UI[Streamlit review UI<br/>human approves/rejects]
    LED --> PROC[processed/<br/>archive]
    Q --> PROC
    CRON[scheduler / CI] --> IN
```

**In one paragraph:** each document's text is read (real Tesseract OCR, or the text sidecar when no OCR engine is present — same downstream path either way), parsed into a raw dict by a deterministic regex parser or an optional Gemini call, then validated in two layers: Pydantic enforces the shape and types, and business rules check that every line's `amount = quantity × unit_price`, the subtotal equals the sum of lines, and the total equals subtotal + tax. Documents that reconcile are upserted into a DuckDB ledger (idempotent on invoice number) and archived. Documents that don't are written to the exception queue as JSON with plain-English reasons and surfaced in a Streamlit UI for a human — the system never resolves an exception on its own.

---

## Design decisions worth calling out

- **Deterministic core, optional intelligence.** Scraping the text, extracting fields, and validating all run with no API key and no cost. Gemini is confined to one optional extraction strategy for messy layouts the regex parser can't handle; set `GEMINI_API_KEY` and it upgrades, set nothing and it falls back — the daily loop stays free.
- **Two-layer validation.** Pydantic catches malformed shapes; explicit business rules catch invoices that are *well-formed but wrong*. The second layer is where real automation earns trust — a total that doesn't equal subtotal + tax is a data-entry error a human must see.
- **Silent-failure detection is the product.** During the build, a blank `Vendor:` line caused the parser to grab the next line as the vendor — a well-formed but wrong extraction that sailed past validation. The fix (line-bounded field capture) and a regression test are in the repo; that class of bug is exactly what this pipeline exists to stop.
- **Idempotent by construction.** The ledger upserts on `invoice_number` (`ON CONFLICT DO UPDATE`), so re-running the inbox never double-books. Proven by a test that processes the same invoices twice and asserts the row count is unchanged.
- **Human-in-the-loop, always.** Nothing is auto-approved out of the exception queue. The review UI shows the reason and the extracted values; a person makes the call.
- **Testable with zero system dependencies.** The synthetic generator emits a text sidecar and ground-truth JSON next to every PDF, so the whole suite runs on a CI runner with no Tesseract, no poppler, and no API key.

---

## Quickstart (free, ~2 minutes)

```bash
git clone <your-fork-url> invoice-automation && cd invoice-automation
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export PYTHONPATH=src                                   # Windows: $env:PYTHONPATH="src"
python -m invoice_automation.cli generate --count 30    # make synthetic invoices
python -m invoice_automation.cli run                    # process -> ledger + exceptions
python -m invoice_automation.cli metrics                # accuracy vs ground truth
python -m invoice_automation.cli review                 # Streamlit exception queue
```

No key needed — it runs on the deterministic parser. To try the LLM path: copy `.env.example` to `.env`, add a free [Gemini key](https://aistudio.google.com/apikey), and set `EXTRACTION_MODE=llm`.

Real Tesseract OCR is optional: install the Tesseract binary + `pip install pytesseract pdf2image` and it OCRs the PDFs directly; without it the pipeline uses the text layer.

---

## Layout

```
src/invoice_automation/
  schemas.py     Pydantic invoice + per-document result contract
  generate.py    synthetic PDF/text/ground-truth generator (+ planted errors)
  ocr.py         Tesseract with text-sidecar fallback
  extract.py     deterministic parser + optional Gemini JSON extraction
  validate.py    shape check + arithmetic reconciliation -> issues
  ledger.py      idempotent DuckDB upsert
  pipeline.py    orchestration: inbox -> ledger | exception queue
  metrics.py     STP rate + per-field accuracy vs ground truth
  review_app.py  Streamlit human-in-the-loop UI
  cli.py         generate | run | metrics | review
tests/           10 tests, no system deps
```

## Test

```bash
pip install pytest && PYTHONPATH=src pytest
```

---

*Built by [MD Minhazur Rahman](https://github.com/minhazda) as a portfolio piece — synthetic data only, no real invoices.*

from datetime import date
from decimal import Decimal

from invoice_automation.ledger import Ledger
from invoice_automation.schemas import Invoice, LineItem


def _invoice(total="106.70"):
    return Invoice(
        vendor="Acme",
        invoice_number="INV-2026-0001",
        invoice_date=date(2026, 3, 4),
        line_items=[LineItem(description="x", quantity=2, unit_price="48.50", amount="97.00")],
        subtotal="97.00",
        tax="9.70",
        total=total,
    )


def test_upsert_is_idempotent(tmp_path):
    led = Ledger(tmp_path / "l.duckdb")
    led.upsert(_invoice(), "a.txt", "deterministic")
    led.upsert(_invoice(), "a.txt", "deterministic")  # same invoice number
    assert led.count() == 1


def test_upsert_updates_in_place(tmp_path):
    led = Ledger(tmp_path / "l.duckdb")
    led.upsert(_invoice(total="106.70"), "a.txt", "deterministic")
    led.upsert(_invoice(total="200.00"), "a.txt", "deterministic")
    assert led.count() == 1
    assert led.total_value() == Decimal("200.00")

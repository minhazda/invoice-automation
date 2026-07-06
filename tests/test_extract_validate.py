from invoice_automation import extract
from invoice_automation.schemas import Severity
from invoice_automation.validate import validate

GOOD = """INVOICE  INV-2026-0001
Vendor: Redpanda Supplies Ltd
Date: 2026-03-04
Currency: USD

Description                     Qty   Unit      Amount
Steel bar 12mm                   2     48.50      97.00

Subtotal: 97.00
Tax (10%): 9.70
TOTAL: 106.70
"""


def test_deterministic_extract_parses_all_fields():
    raw, mode = extract.extract(GOOD, mode="deterministic")
    assert mode == "deterministic"
    assert raw["vendor"] == "Redpanda Supplies Ltd"
    assert raw["invoice_number"] == "INV-2026-0001"
    assert raw["invoice_date"] == "2026-03-04"
    assert raw["total"] == "106.70"
    assert len(raw["line_items"]) == 1
    assert raw["line_items"][0]["amount"] == "97.00"


def test_clean_invoice_is_straight_through():
    raw, mode = extract.extract(GOOD, mode="deterministic")
    result = validate(raw, "INV-2026-0001.txt", mode)
    assert result.severity is Severity.OK
    assert result.straight_through
    assert result.issues == []


def test_arithmetic_mismatch_becomes_exception():
    raw, _ = extract.extract(GOOD, mode="deterministic")
    raw["total"] = "120.07"  # subtotal+tax would be 106.70
    result = validate(raw, "bad.txt", "deterministic")
    assert result.severity is Severity.EXCEPTION
    assert any("total" in i for i in result.issues)


def test_missing_vendor_becomes_exception():
    raw, _ = extract.extract(GOOD, mode="deterministic")
    raw["vendor"] = ""
    result = validate(raw, "bad.txt", "deterministic")
    assert result.severity is Severity.EXCEPTION


def test_blank_vendor_line_does_not_grab_next_line():
    # Regression: an empty "Vendor:" line must not capture the following line.
    text = GOOD.replace("Vendor: Redpanda Supplies Ltd", "Vendor:")
    raw, _ = extract.extract(text, mode="deterministic")
    assert raw["vendor"] == ""
    assert raw["invoice_date"] == "2026-03-04"  # the line that used to be stolen
    result = validate(raw, "blank.txt", "deterministic")
    assert result.severity is Severity.EXCEPTION

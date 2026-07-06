"""Business-rule validation on top of the Pydantic shape check.

A document is straight-through only if it parses *and* its arithmetic
reconciles. Everything else returns an ``EXCEPTION`` result carrying plain
issue strings a human reviewer can act on — never a stack trace.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from .schemas import Invoice, ProcessResult, Severity

TOLERANCE = Decimal("0.01")


def validate(raw: dict, source_file: str, extraction_mode: str = "unknown") -> ProcessResult:
    try:
        invoice = Invoice.model_validate(raw)
    except ValidationError as exc:
        issues = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return ProcessResult(
            source_file=source_file,
            severity=Severity.EXCEPTION,
            issues=issues or ["schema validation failed"],
            extraction_mode=extraction_mode,
        )

    issues = _business_rules(invoice)
    return ProcessResult(
        source_file=source_file,
        severity=Severity.EXCEPTION if issues else Severity.OK,
        invoice=invoice,
        issues=issues,
        extraction_mode=extraction_mode,
    )


def _business_rules(inv: Invoice) -> list[str]:
    issues: list[str] = []
    try:
        line_sum = Decimal("0.00")
        for i, li in enumerate(inv.line_items, 1):
            expected = (li.quantity * li.unit_price).quantize(Decimal("0.01"))
            if abs(expected - li.amount) > TOLERANCE:
                issues.append(f"line {i} amount {li.amount} != quantity*unit_price {expected}")
            line_sum += li.amount

        if not inv.line_items:
            issues.append("no line items found")

        if abs(line_sum - inv.subtotal) > TOLERANCE:
            issues.append(f"subtotal {inv.subtotal} != sum of line amounts {line_sum}")

        expected_total = (inv.subtotal + inv.tax).quantize(Decimal("0.01"))
        if abs(expected_total - inv.total) > TOLERANCE:
            issues.append(f"total {inv.total} != subtotal+tax {expected_total}")
    except InvalidOperation:
        issues.append("could not compute arithmetic on amounts")
    return issues

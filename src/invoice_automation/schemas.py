"""Typed contract for an invoice and the pipeline's per-document result.

Pydantic does the shape/type enforcement; `validate.py` layers the business
rules (arithmetic consistency, required-field policy) on top. Keeping the two
separate means a malformed extraction is rejected the same way whether it came
from the LLM or the deterministic parser.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class LineItem(BaseModel):
    description: str
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    amount: Decimal = Field(ge=0)

    @field_validator("quantity", "unit_price", "amount", mode="before")
    @classmethod
    def _coerce_money(cls, v: object) -> object:
        # Accept "1,234.50", "$12.00", plain numbers, or Decimal.
        if isinstance(v, str):
            v = v.replace(",", "").replace("$", "").replace("€", "").strip()
        return v


class Invoice(BaseModel):
    vendor: str = Field(min_length=1)
    invoice_number: str = Field(min_length=1)
    invoice_date: date
    currency: str = "USD"
    line_items: list[LineItem]
    subtotal: Decimal = Field(ge=0)
    tax: Decimal = Field(ge=0)
    total: Decimal = Field(gt=0)

    @field_validator("subtotal", "tax", "total", mode="before")
    @classmethod
    def _coerce_money(cls, v: object) -> object:
        if isinstance(v, str):
            v = v.replace(",", "").replace("$", "").replace("€", "").strip()
        return v


class Severity(StrEnum):
    OK = "ok"
    EXCEPTION = "exception"


class ProcessResult(BaseModel):
    """Outcome of running one document through the pipeline."""

    source_file: str
    severity: Severity
    invoice: Invoice | None = None
    issues: list[str] = Field(default_factory=list)
    extraction_mode: str = "unknown"

    @property
    def straight_through(self) -> bool:
        """True when the document needed no human touch."""
        return self.severity is Severity.OK and not self.issues

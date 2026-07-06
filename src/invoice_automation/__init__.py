"""Document-intake automation for invoices.

PDF in -> OCR/text -> structured extraction -> business-rule validation ->
DuckDB ledger, with anything that fails validation routed to a human-review
exception queue. The core loop is deterministic and free; an LLM is an
optional accelerator the pipeline degrades past cleanly.
"""

__version__ = "0.1.0"

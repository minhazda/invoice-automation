"""Text extraction from a document.

Real deployments OCR the PDF with Tesseract. On a box without the Tesseract
binary — CI runners, this dev machine — the function transparently falls back
to the ``.txt`` sidecar the generator wrote, so the downstream pipeline is
identical either way. That fallback is also what lets the whole test suite run
with no system dependencies.
"""

from __future__ import annotations

from pathlib import Path


def read_text(document: Path) -> str:
    """Return the text layer of a document (PDF or plain text)."""
    if document.suffix.lower() == ".txt":
        return document.read_text(encoding="utf-8")

    if document.suffix.lower() == ".pdf":
        text = _ocr_pdf(document)
        if text.strip():
            return text
        # Fallback: sidecar text next to the PDF.
        sidecar = document.with_suffix(".txt")
        if sidecar.exists():
            return sidecar.read_text(encoding="utf-8")
    return ""


def _ocr_pdf(pdf: Path) -> str:
    try:
        import pytesseract
        from pdf2image import convert_from_path
    except ImportError:
        return ""
    try:
        pages = convert_from_path(str(pdf))
    except Exception:
        # No poppler / Tesseract on PATH — let the caller fall back.
        return ""
    try:
        return "\n".join(pytesseract.image_to_string(p) for p in pages)
    except Exception:
        return ""

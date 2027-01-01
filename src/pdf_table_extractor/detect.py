"""Decide whether a PDF has a usable text layer or needs OCR."""

from __future__ import annotations

from pathlib import Path

import pdfplumber

# Scanned pages often yield no text, or a handful of stray characters from
# metadata. Digital invoices in this project contain far more than this.
MIN_TEXT_CHARS = 40


def extract_text_length(path: str | Path) -> int:
    """Count non-whitespace characters pdfplumber can read from every page."""
    total = 0
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            total += len("".join(text.split()))
    return total


def classify_pdf(path: str | Path) -> str:
    """Return ``digital`` when a text layer is present, otherwise ``scanned``."""
    if extract_text_length(path) >= MIN_TEXT_CHARS:
        return "digital"
    return "scanned"

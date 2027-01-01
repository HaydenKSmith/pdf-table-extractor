"""Parse quantities, money amounts, and dates from invoice text."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

# Strip currency symbols and thousands separators before Decimal conversion.
_MONEY_CLEAN = re.compile(r"[^\d.\-]")

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%d %B %Y",
    "%d %b %Y",
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B, %Y",
)


def parse_decimal(value: object) -> Optional[Decimal]:
    """Return a Decimal, or None if the value is empty or not numeric."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))

    text = str(value).strip()
    if not text:
        return None

    # Keep a leading minus; drop $, commas, and spaces.
    negative = text.startswith("(") and text.endswith(")")
    cleaned = _MONEY_CLEAN.sub("", text.replace(",", ""))
    if cleaned in {"", ".", "-", "-."}:
        return None
    try:
        number = Decimal(cleaned)
    except InvalidOperation:
        return None
    return -number if negative else number


def format_decimal(value: Optional[Decimal], places: int = 2) -> str:
    """Format a Decimal for messages; empty string when missing."""
    if value is None:
        return ""
    quant = Decimal("1").scaleb(-places)
    return str(value.quantize(quant))


def normalize_date(value: str) -> str:
    """Return an ISO date when the text matches a known format, else the original."""
    text = (value or "").strip()
    if not text:
        return ""
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text

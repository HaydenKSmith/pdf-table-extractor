"""Turn invoice text and table grids into headers and normalised line items."""

from __future__ import annotations

import re
from typing import Iterable, Optional

from pdf_table_extractor.models import InvoiceHeader, LineItem
from pdf_table_extractor.numbers import normalize_date, parse_decimal

# Header labels seen on typical supplier invoices. Matching is case-insensitive.
_INVOICE_NUMBER = re.compile(
    r"(?im)^\s*(?:invoice\s*(?:number|no\.?|#)|inv(?:oice)?\s*#)\s*[:\-]?\s*(\S+)\s*$"
)
_INVOICE_DATE = re.compile(
    r"(?im)^\s*(?:invoice\s*date|date)\s*[:\-]?\s*(.+?)\s*$"
)
_INVOICE_TOTAL = re.compile(
    r"(?im)^\s*(?:invoice\s*total|amount\s*due|total\s*due|grand\s*total|balance\s*due)"
    r"\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)\s*$"
)
_SUPPLIER_LABEL = re.compile(
    r"(?im)^\s*(?:supplier|vendor|from|sold\s*by)\s*[:\-]\s*(.+?)\s*$"
)

# Map messy table headings onto the canonical field names.
_HEADER_ALIASES = {
    "item": "item",
    "item code": "item",
    "sku": "item",
    "code": "item",
    "part": "item",
    "part number": "item",
    "description": "description",
    "desc": "description",
    "details": "description",
    "qty": "qty",
    "quantity": "qty",
    "qty.": "qty",
    "unit": "unit",
    "uom": "unit",
    "u/m": "unit",
    "unit price": "unit_price",
    "price": "unit_price",
    "unitprice": "unit_price",
    "rate": "unit_price",
    "line total": "line_total",
    "amount": "line_total",
    "extended": "line_total",
    "ext price": "line_total",
    "ext. price": "line_total",
    "total": "line_total",
}

_SKIP_ROW = re.compile(
    r"(?i)^\s*(subtotal|invoice\s*total|amount\s*due|grand\s*total|tax|vat|total)\b"
)

# Fallback for OCR or text dumps where each line is:
# ITEM  description words  QTY  UNIT  PRICE  TOTAL
_LINE_ITEM_TEXT = re.compile(
    r"^(?P<item>[A-Za-z0-9][A-Za-z0-9._/-]*)\s+"
    r"(?P<description>.+?)\s+"
    r"(?P<qty>\d+(?:\.\d+)?)\s+"
    r"(?P<unit>[A-Za-z]{1,8})\s+"
    r"(?P<unit_price>\$?\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s+"
    r"(?P<line_total>\$?\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*$"
)

_REQUIRED_TABLE_FIELDS = {"item", "qty", "unit_price", "line_total"}


def _clean_cell(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _clean_ocr_line(value: str) -> str:
    """Drop table-rule artefacts that Tesseract often reads as punctuation."""
    text = (value or "").replace("|", " ").replace("¦", " ")
    text = text.replace("“", "").replace("”", "").replace('"', "")
    text = text.replace("‘", "").replace("’", "")
    return re.sub(r"\s+", " ", text).strip()


def _canonical_header(label: str) -> Optional[str]:
    key = _clean_cell(label).lower().rstrip(":")
    return _HEADER_ALIASES.get(key)


def parse_header(text: str, source_file: str = "", method: str = "") -> InvoiceHeader:
    """Pull supplier, invoice number, date, and invoice total from page text."""
    header = InvoiceHeader(source_file=source_file, extraction_method=method)
    if not text:
        return header

    labelled = _SUPPLIER_LABEL.search(text)
    if labelled:
        header.supplier = labelled.group(1).strip()
    else:
        header.supplier = _first_supplier_line(text)

    number = _INVOICE_NUMBER.search(text)
    if number:
        header.invoice_number = number.group(1).strip()

    date_match = _INVOICE_DATE.search(text)
    if date_match:
        header.invoice_date = normalize_date(date_match.group(1))

    total = _INVOICE_TOTAL.search(text)
    if total:
        header.invoice_total = parse_decimal(total.group(1))

    return header


def _first_supplier_line(text: str) -> str:
    """Use the first substantial line that is not a document title or field label."""
    skip_exact = {"invoice", "tax invoice", "bill", "statement"}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower() in skip_exact:
            continue
        if _INVOICE_NUMBER.match(line) or _INVOICE_DATE.match(line) or _INVOICE_TOTAL.match(line):
            continue
        if re.match(r"(?i)^(bill\s*to|ship\s*to|invoice|date|page)\b", line):
            continue
        return line
    return ""


def table_looks_like_line_items(rows: list[list]) -> bool:
    """True when the first row maps onto the expected line-item columns."""
    if not rows:
        return False
    mapped = {_canonical_header(cell) for cell in rows[0]}
    mapped.discard(None)
    return _REQUIRED_TABLE_FIELDS.issubset(mapped)


def line_items_from_table(
    rows: list[list],
    header: InvoiceHeader,
    page: int,
) -> list[LineItem]:
    """Convert a header-plus-body table into LineItem records."""
    if not table_looks_like_line_items(rows):
        return []

    columns = [_canonical_header(cell) for cell in rows[0]]
    items: list[LineItem] = []
    for raw in rows[1:]:
        cells = [_clean_cell(cell) for cell in raw]
        if not any(cells):
            continue
        joined = " ".join(cells)
        if _SKIP_ROW.match(joined):
            continue

        values: dict[str, str] = {}
        for index, field in enumerate(columns):
            if field is None or index >= len(cells):
                continue
            # Keep the first mapping if a heading is repeated.
            values.setdefault(field, cells[index])

        item_code = values.get("item", "")
        if not item_code or _SKIP_ROW.match(item_code):
            continue

        items.append(
            LineItem(
                source_file=header.source_file,
                supplier=header.supplier,
                invoice_number=header.invoice_number,
                invoice_date=header.invoice_date,
                item=item_code,
                description=values.get("description", ""),
                qty=parse_decimal(values.get("qty")),
                unit=values.get("unit", ""),
                unit_price=parse_decimal(values.get("unit_price")),
                line_total=parse_decimal(values.get("line_total")),
                extraction_method=header.extraction_method,
                page=page,
            )
        )
    return items


def line_items_from_text(
    text: str,
    header: InvoiceHeader,
    page: int,
) -> list[LineItem]:
    """Parse line items from plain text when a table grid is not available."""
    items: list[LineItem] = []
    for raw in (text or "").splitlines():
        line = _clean_ocr_line(raw)
        if not line or _SKIP_ROW.match(line):
            continue
        match = _LINE_ITEM_TEXT.match(line)
        if not match:
            continue
        items.append(
            LineItem(
                source_file=header.source_file,
                supplier=header.supplier,
                invoice_number=header.invoice_number,
                invoice_date=header.invoice_date,
                item=match.group("item"),
                description=match.group("description").strip(),
                qty=parse_decimal(match.group("qty")),
                unit=match.group("unit"),
                unit_price=parse_decimal(match.group("unit_price")),
                line_total=parse_decimal(match.group("line_total")),
                extraction_method=header.extraction_method,
                page=page,
            )
        )
    return items


def line_items_from_ocr_rows(
    rows: Iterable[dict],
    header: InvoiceHeader,
    page: int,
) -> list[LineItem]:
    """Rebuild line items from OCR word boxes grouped into rows.

    Each row dict has ``words`` (with text/left/width) and ``text``. After the
    column-heading row is found, later words are assigned to the nearest heading
    by horizontal position. If that reconstruction finds nothing, fall back to
    parsing each row as a single text line.
    """
    row_list = list(rows)
    header_index = None
    header_words: list[dict] = []

    for index, row in enumerate(row_list):
        labels = [_canonical_header(word["text"]) for word in row["words"]]
        # Headings such as "Unit Price" arrive as two OCR words; also try pairs.
        paired = _pair_header_labels(row["words"])
        fields = {label for label in labels if label} | {label for label, _ in paired if label}
        if _REQUIRED_TABLE_FIELDS.issubset(fields) or (
            "item" in fields and "qty" in fields and "line_total" in fields
        ):
            header_index = index
            header_words = _header_anchors(row["words"])
            break

    items: list[LineItem] = []
    if header_index is not None and header_words:
        for row in row_list[header_index + 1 :]:
            text = row.get("text", "")
            if _SKIP_ROW.match(text):
                break
            assigned = _assign_words_to_columns(row["words"], header_words)
            if not assigned.get("item"):
                continue
            if _SKIP_ROW.match(assigned.get("item", "")):
                break
            items.append(
                LineItem(
                    source_file=header.source_file,
                    supplier=header.supplier,
                    invoice_number=header.invoice_number,
                    invoice_date=header.invoice_date,
                    item=assigned.get("item", ""),
                    description=assigned.get("description", ""),
                    qty=parse_decimal(assigned.get("qty")),
                    unit=assigned.get("unit", ""),
                    unit_price=parse_decimal(assigned.get("unit_price")),
                    line_total=parse_decimal(assigned.get("line_total")),
                    extraction_method=header.extraction_method,
                    page=page,
                )
            )

    if items:
        return items

    joined = "\n".join(row.get("text", "") for row in row_list)
    return line_items_from_text(joined, header, page)


def _pair_header_labels(words: list[dict]) -> list[tuple[Optional[str], dict]]:
    """Map single words and adjacent pairs (Unit + Price) onto field names."""
    paired: list[tuple[Optional[str], dict]] = []
    index = 0
    while index < len(words):
        single = _canonical_header(words[index]["text"])
        if index + 1 < len(words):
            combo = f"{words[index]['text']} {words[index + 1]['text']}"
            combined = _canonical_header(combo)
            if combined:
                paired.append((combined, words[index]))
                index += 2
                continue
        paired.append((single, words[index]))
        index += 1
    return paired


def _header_anchors(words: list[dict]) -> list[tuple[str, float]]:
    """Return (field, left-edge) anchors for each recognised column heading.

    Left edges work better than centres: a wide Description column would
    otherwise lose trailing words to the Qty column.
    """
    anchors: list[tuple[str, float]] = []
    for field, word in _pair_header_labels(words):
        if not field:
            continue
        anchors.append((field, float(word["left"])))
    anchors.sort(key=lambda anchor: anchor[1])
    return anchors


def _assign_words_to_columns(
    words: list[dict],
    anchors: list[tuple[str, float]],
) -> dict[str, str]:
    """Drop each OCR word into the column whose heading starts at or before it."""
    buckets: dict[str, list[str]] = {field: [] for field, _ in anchors}
    # A small left margin lets a data value sit slightly left of its heading.
    margin = 18
    for word in words:
        x = float(word["left"])
        chosen = anchors[0][0]
        for field, left in anchors:
            if x + margin >= left:
                chosen = field
            else:
                break
        buckets[chosen].append(word["text"])
    return {field: " ".join(parts).strip() for field, parts in buckets.items()}

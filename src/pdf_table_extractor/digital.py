"""Extract headers and line-item tables from PDFs that already contain text."""

from __future__ import annotations

from pathlib import Path

import pdfplumber

from pdf_table_extractor.models import FileExtraction, InvoiceHeader, LineItem
from pdf_table_extractor.parse import (
    line_items_from_table,
    line_items_from_text,
    parse_header,
    table_looks_like_line_items,
)


def extract_digital(path: str | Path) -> FileExtraction:
    """Read a digital invoice with pdfplumber and return normalised rows."""
    source = Path(path)
    pages_text: list[str] = []
    tables_by_page: list[tuple[int, list[list]]] = []

    with pdfplumber.open(source) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            pages_text.append(page.extract_text() or "")
            for table in page.extract_tables() or []:
                if table:
                    tables_by_page.append((page_number, table))

    full_text = "\n".join(pages_text)
    header = parse_header(full_text, source_file=source.name, method="digital")

    line_items: list[LineItem] = []
    for page_number, table in tables_by_page:
        if table_looks_like_line_items(table):
            line_items.extend(line_items_from_table(table, header, page_number))

    # Some digital PDFs draw columns without ruling lines, so pdfplumber may
    # miss the table. Fall back to parsing the text line by line.
    if not line_items:
        for page_number, text in enumerate(pages_text, start=1):
            line_items.extend(line_items_from_text(text, header, page_number))

    return FileExtraction(header=header, line_items=line_items, kind="digital")

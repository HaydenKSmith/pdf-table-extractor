"""Shared data structures for extraction, validation, and export."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional


# Canonical column order used in spreadsheets and CSV files.
LINE_ITEM_COLUMNS = [
    "source_file",
    "supplier",
    "invoice_number",
    "invoice_date",
    "item",
    "description",
    "qty",
    "unit",
    "unit_price",
    "line_total",
    "extraction_method",
    "page",
]

EXCEPTION_COLUMNS = [
    "source_file",
    "invoice_number",
    "item",
    "issue",
    "detail",
]


@dataclass
class InvoiceHeader:
    """Header fields that apply to every line on one invoice."""

    supplier: str = ""
    invoice_number: str = ""
    invoice_date: str = ""
    invoice_total: Optional[Decimal] = None
    source_file: str = ""
    extraction_method: str = ""


@dataclass
class LineItem:
    """One normalised invoice line, ready for a spreadsheet row."""

    source_file: str
    supplier: str
    invoice_number: str
    invoice_date: str
    item: str
    description: str
    qty: Optional[Decimal]
    unit: str
    unit_price: Optional[Decimal]
    line_total: Optional[Decimal]
    extraction_method: str
    page: int

    def as_row(self) -> dict:
        return {
            "source_file": self.source_file,
            "supplier": self.supplier,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "item": self.item,
            "description": self.description,
            "qty": self.qty,
            "unit": self.unit,
            "unit_price": self.unit_price,
            "line_total": self.line_total,
            "extraction_method": self.extraction_method,
            "page": self.page,
        }


@dataclass
class ExceptionRecord:
    """A validation or extraction problem written to the Exceptions sheet."""

    source_file: str
    invoice_number: str
    item: str
    issue: str
    detail: str

    def as_row(self) -> dict:
        return {
            "source_file": self.source_file,
            "invoice_number": self.invoice_number,
            "item": self.item,
            "issue": self.issue,
            "detail": self.detail,
        }


@dataclass
class FileExtraction:
    """Result of reading a single PDF."""

    header: InvoiceHeader
    line_items: list[LineItem] = field(default_factory=list)
    exceptions: list[ExceptionRecord] = field(default_factory=list)
    kind: str = ""  # "digital" or "scanned"


@dataclass
class BatchResult:
    """Combined result of processing one file or a folder of PDFs."""

    line_items: list[LineItem] = field(default_factory=list)
    exceptions: list[ExceptionRecord] = field(default_factory=list)
    headers: list[InvoiceHeader] = field(default_factory=list)
    files_processed: int = 0
    digital_count: int = 0
    scanned_count: int = 0
    failed_count: int = 0

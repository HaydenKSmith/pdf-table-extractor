"""Flag missing fields, line-total arithmetic errors, and invoice total mismatches."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from pdf_table_extractor.models import ExceptionRecord, FileExtraction, InvoiceHeader, LineItem
from pdf_table_extractor.numbers import format_decimal

# Currency amounts are compared to the nearest cent.
TOLERANCE = Decimal("0.01")

HEADER_FIELDS = (
    ("supplier", "supplier"),
    ("invoice_number", "invoice number"),
    ("invoice_date", "invoice date"),
)

LINE_FIELDS = (
    ("item", "item"),
    ("description", "description"),
    ("qty", "quantity"),
    ("unit", "unit"),
    ("unit_price", "unit price"),
    ("line_total", "line total"),
)


def _is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _close(left: Decimal, right: Decimal) -> bool:
    return abs(left - right) <= TOLERANCE


def validate_extraction(extraction: FileExtraction) -> list[ExceptionRecord]:
    """Return Exceptions-sheet rows for one invoice."""
    issues = list(extraction.exceptions)
    fatal = {"ocr_unavailable", "ocr_failed", "extraction_failed"}
    if any(record.issue in fatal for record in issues):
        return issues

    header = extraction.header
    source = header.source_file
    number = header.invoice_number

    for attr, label in HEADER_FIELDS:
        if _is_blank(getattr(header, attr)):
            issues.append(
                ExceptionRecord(
                    source_file=source,
                    invoice_number=number,
                    item="",
                    issue="missing_field",
                    detail=f"Missing {label}.",
                )
            )

    if not extraction.line_items and not any(
        record.issue in {"ocr_unavailable", "ocr_failed", "no_line_items", "extraction_failed"}
        for record in issues
    ):
        issues.append(
            ExceptionRecord(
                source_file=source,
                invoice_number=number,
                item="",
                issue="no_line_items",
                detail="No line items were extracted from this invoice.",
            )
        )

    printed_totals: list[Decimal] = []
    for item in extraction.line_items:
        issues.extend(_validate_line(item))
        if item.line_total is not None:
            printed_totals.append(item.line_total)

    issues.extend(_validate_invoice_total(header, printed_totals))
    return issues


def _validate_line(item: LineItem) -> list[ExceptionRecord]:
    issues: list[ExceptionRecord] = []
    for attr, label in LINE_FIELDS:
        if _is_blank(getattr(item, attr)):
            issues.append(
                ExceptionRecord(
                    source_file=item.source_file,
                    invoice_number=item.invoice_number,
                    item=item.item,
                    issue="missing_field",
                    detail=f"Missing {label} on line {item.item or '(unknown item)'}.",
                )
            )

    if item.qty is not None and item.unit_price is not None and item.line_total is not None:
        expected = (item.qty * item.unit_price).quantize(Decimal("0.01"))
        if not _close(expected, item.line_total):
            issues.append(
                ExceptionRecord(
                    source_file=item.source_file,
                    invoice_number=item.invoice_number,
                    item=item.item,
                    issue="line_total_mismatch",
                    detail=(
                        f"Line total {format_decimal(item.line_total)} does not equal "
                        f"quantity {format_decimal(item.qty, 2)} × unit price "
                        f"{format_decimal(item.unit_price)} "
                        f"(expected {format_decimal(expected)})."
                    ),
                )
            )
    return issues


def _validate_invoice_total(
    header: InvoiceHeader,
    printed_totals: list[Decimal],
) -> list[ExceptionRecord]:
    if header.invoice_total is None:
        return [
            ExceptionRecord(
                source_file=header.source_file,
                invoice_number=header.invoice_number,
                item="",
                issue="missing_field",
                detail="Missing invoice total.",
            )
        ]

    if not printed_totals:
        return []

    summed = sum(printed_totals, Decimal("0")).quantize(Decimal("0.01"))
    if not _close(summed, header.invoice_total):
        return [
            ExceptionRecord(
                source_file=header.source_file,
                invoice_number=header.invoice_number,
                item="",
                issue="invoice_total_mismatch",
                detail=(
                    f"Invoice total {format_decimal(header.invoice_total)} does not equal "
                    f"the sum of line totals {format_decimal(summed)}."
                ),
            )
        ]
    return []

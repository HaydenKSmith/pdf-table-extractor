"""Validation rules for line totals, invoice totals, and missing fields."""

from decimal import Decimal

from pdf_table_extractor.models import FileExtraction, InvoiceHeader, LineItem
from pdf_table_extractor.validate import validate_extraction


def _line(**overrides) -> LineItem:
    values = dict(
        source_file="CRF-1104.pdf",
        supplier="Cedar Ridge Fasteners",
        invoice_number="CRF-1104",
        invoice_date="2026-03-21",
        item="SS-M10",
        description="Stainless set screw M10 x 20",
        qty=Decimal("12"),
        unit="ea",
        unit_price=Decimal("4.50"),
        line_total=Decimal("54.00"),
        extraction_method="digital",
        page=1,
    )
    values.update(overrides)
    return LineItem(**values)


def _extraction(header=None, lines=None) -> FileExtraction:
    header = header or InvoiceHeader(
        supplier="Cedar Ridge Fasteners",
        invoice_number="CRF-1104",
        invoice_date="2026-03-21",
        invoice_total=Decimal("54.00"),
        source_file="CRF-1104.pdf",
        extraction_method="digital",
    )
    return FileExtraction(header=header, line_items=lines or [_line()], kind="digital")


def test_clean_invoice_has_no_exceptions():
    assert validate_extraction(_extraction()) == []


def test_line_total_mismatch_is_flagged():
    extraction = _extraction(lines=[_line(line_total=Decimal("50.00"))])
    extraction.header.invoice_total = Decimal("50.00")
    issues = validate_extraction(extraction)
    assert any(issue.issue == "line_total_mismatch" for issue in issues)
    mismatch = next(issue for issue in issues if issue.issue == "line_total_mismatch")
    assert "54.00" in mismatch.detail
    assert mismatch.item == "SS-M10"


def test_invoice_total_mismatch_is_flagged():
    extraction = _extraction()
    extraction.header.invoice_total = Decimal("60.00")
    issues = validate_extraction(extraction)
    assert any(issue.issue == "invoice_total_mismatch" for issue in issues)


def test_missing_header_and_line_fields_are_flagged():
    header = InvoiceHeader(
        supplier="",
        invoice_number="",
        invoice_date="",
        invoice_total=None,
        source_file="blank.pdf",
    )
    line = _line(item="", description="", qty=None, unit="", unit_price=None, line_total=None)
    issues = validate_extraction(_extraction(header=header, lines=[line]))
    details = " ".join(issue.detail for issue in issues)
    assert "Missing supplier" in details
    assert "Missing invoice number" in details
    assert "Missing invoice date" in details
    assert "Missing quantity" in details
    assert "Missing invoice total" in details

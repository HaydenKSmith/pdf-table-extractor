"""pdfplumber extraction against generated digital invoices."""

from decimal import Decimal

from pdf_table_extractor.digital import extract_digital
from pdf_table_extractor.pipeline import extract_file


def test_extract_clean_northline_invoice(invoice_dir):
    result = extract_digital(invoice_dir / "NIS-24018.pdf")
    assert result.header.supplier == "Northline Industrial Supply"
    assert result.header.invoice_number == "NIS-24018"
    assert result.header.invoice_date == "2026-03-12"
    assert result.header.invoice_total == Decimal("55.00")
    assert [item.item for item in result.line_items] == [
        "HB-M8-40",
        "NW-M8",
        "FW-M8",
        "TH-M8",
    ]
    assert result.line_items[0].qty == Decimal("100")
    assert result.line_items[0].unit == "ea"
    assert result.line_items[0].unit_price == Decimal("0.18")
    assert result.line_items[0].line_total == Decimal("18.00")
    assert result.line_items[0].extraction_method == "digital"


def test_extract_packaging_invoice(invoice_dir):
    result = extract_digital(invoice_dir / "HPP-8812.pdf")
    assert result.header.invoice_number == "HPP-8812"
    assert len(result.line_items) == 3
    assert result.line_items[1].unit == "rl"
    assert sum(item.line_total for item in result.line_items) == Decimal("166.90")


def test_mismatch_invoice_is_extracted_then_flagged(invoice_dir):
    result = extract_file(invoice_dir / "CRF-1104.pdf")
    assert len(result.line_items) == 2
    issues = {record.issue for record in result.exceptions}
    assert "line_total_mismatch" in issues
    assert "invoice_total_mismatch" in issues

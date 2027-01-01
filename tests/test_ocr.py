"""OCR extraction of a rasterised invoice. Skipped when Tesseract is absent."""

from decimal import Decimal

import pytest

from pdf_table_extractor.ocr import extract_scanned, ocr_dependencies_available
from pdf_table_extractor.pipeline import extract_batch, extract_file


def test_ocr_availability_reports_missing_tools(monkeypatch):
    monkeypatch.setattr("pdf_table_extractor.ocr.shutil.which", lambda _name: None)
    available, reason = ocr_dependencies_available()
    assert available is False
    assert "Tesseract" in reason


def test_scanned_file_without_ocr_is_recorded_and_batch_continues(invoice_dir, monkeypatch):
    monkeypatch.setattr(
        "pdf_table_extractor.ocr.ocr_dependencies_available",
        lambda: (False, "OCR is unavailable: Tesseract OCR (tesseract)"),
    )
    result = extract_batch(invoice_dir)
    assert result.digital_count == 3
    assert result.scanned_count == 1
    assert any(record.issue == "ocr_unavailable" for record in result.exceptions)
    # Digital invoices still produce line items when OCR cannot run.
    assert len(result.line_items) == 9


@pytest.mark.ocr
def test_scanned_invoice_ocr_recovers_header_and_lines(invoice_dir):
    result = extract_scanned(invoice_dir / "HPP-8812-scanned.pdf")
    assert result.header.invoice_number == "HPP-8812"
    assert result.header.supplier.startswith("Harbor")
    assert result.header.invoice_date == "2026-03-18"
    assert len(result.line_items) == 3
    assert [item.item for item in result.line_items] == ["CT-2416", "PW-500", "LB-500"]
    assert result.line_items[0].qty == Decimal("50")
    assert result.line_items[0].unit_price == Decimal("1.25")
    assert result.line_items[0].line_total == Decimal("62.50")
    assert all(item.extraction_method == "ocr" for item in result.line_items)


@pytest.mark.ocr
def test_scanned_invoice_passes_validation(invoice_dir):
    result = extract_file(invoice_dir / "HPP-8812-scanned.pdf")
    assert result.kind == "scanned"
    blocking = [
        record
        for record in result.exceptions
        if record.issue in {"line_total_mismatch", "invoice_total_mismatch", "no_line_items"}
    ]
    assert blocking == []

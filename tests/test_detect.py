"""Digital vs scanned classification."""

from pdf_table_extractor.detect import classify_pdf


def test_digital_invoice_has_text_layer(invoice_dir):
    assert classify_pdf(invoice_dir / "NIS-24018.pdf") == "digital"
    assert classify_pdf(invoice_dir / "HPP-8812.pdf") == "digital"


def test_rasterised_invoice_is_classified_as_scanned(invoice_dir):
    assert classify_pdf(invoice_dir / "HPP-8812-scanned.pdf") == "scanned"

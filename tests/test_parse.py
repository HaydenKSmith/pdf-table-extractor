"""Header and line-item parsing from text and tables."""

from decimal import Decimal

from pdf_table_extractor.parse import (
    line_items_from_table,
    line_items_from_text,
    parse_header,
    table_looks_like_line_items,
)


INVOICE_TEXT = """Northline Industrial Supply
1840 Warehouse Road, Columbus, OH 43215
INVOICE
Invoice Number: NIS-24018
Invoice Date: 2026-03-12
Bill To: Westfield Assembly Plant - Purchasing
Item Description Qty Unit Unit Price Line Total
HB-M8-40 Hex bolt M8 x 40 mm, zinc 100 ea 0.18 18.00
NW-M8 Nylon lock nut M8 100 ea 0.07 7.00
Invoice Total: 25.00
"""


def test_parse_header_reads_supplier_number_date_and_total():
    header = parse_header(INVOICE_TEXT, source_file="NIS-24018.pdf", method="digital")
    assert header.supplier == "Northline Industrial Supply"
    assert header.invoice_number == "NIS-24018"
    assert header.invoice_date == "2026-03-12"
    assert header.invoice_total == Decimal("25.00")


def test_table_detection_requires_line_item_headings():
    rows = [
        ["Item", "Description", "Qty", "Unit", "Unit Price", "Line Total"],
        ["HB-M8-40", "Hex bolt", "100", "ea", "0.18", "18.00"],
    ]
    assert table_looks_like_line_items(rows)
    assert not table_looks_like_line_items([["Note", "Value"], ["Thanks", "1"]])


def test_line_items_from_table_normalises_columns():
    header = parse_header(INVOICE_TEXT, source_file="NIS-24018.pdf", method="digital")
    rows = [
        ["Item", "Description", "Qty", "Unit", "Unit Price", "Line Total"],
        ["HB-M8-40", "Hex bolt M8 x 40 mm, zinc", "100", "ea", "0.18", "18.00"],
        ["NW-M8", "Nylon lock nut M8", "100", "ea", "0.07", "7.00"],
    ]
    items = line_items_from_table(rows, header, page=1)
    assert len(items) == 2
    assert items[0].item == "HB-M8-40"
    assert items[0].qty == Decimal("100")
    assert items[0].unit_price == Decimal("0.18")
    assert items[0].line_total == Decimal("18.00")
    assert items[0].supplier == "Northline Industrial Supply"
    assert items[1].description == "Nylon lock nut M8"


def test_line_items_from_text_reads_spaced_rows():
    header = parse_header(INVOICE_TEXT, source_file="NIS-24018.pdf", method="ocr")
    items = line_items_from_text(INVOICE_TEXT, header, page=1)
    assert [item.item for item in items] == ["HB-M8-40", "NW-M8"]
    assert items[0].unit == "ea"

"""Excel and CSV writers."""

from openpyxl import load_workbook

from pdf_table_extractor.export import write_csv, write_xlsx
from pdf_table_extractor.pipeline import extract_batch


def test_xlsx_has_line_items_exceptions_and_summary(invoice_dir, tmp_path):
    result = extract_batch(invoice_dir / "NIS-24018.pdf")
    path = write_xlsx(result, tmp_path / "out.xlsx")
    workbook = load_workbook(path)
    assert workbook.sheetnames == ["Line Items", "Exceptions", "Summary"]
    items = workbook["Line Items"]
    assert items["A1"].value == "Source File"
    assert items["E2"].value == "HB-M8-40"
    assert items.max_row == 5  # header + 4 lines
    summary = {row[0].value: row[1].value for row in workbook["Summary"].iter_rows(min_row=2)}
    assert summary["Files processed"] == 1
    assert summary["Line items"] == 4


def test_csv_writes_line_items_and_exceptions(invoice_dir, tmp_path):
    result = extract_batch(invoice_dir / "CRF-1104.pdf")
    line_path, exceptions_path = write_csv(result, tmp_path / "batch.csv")
    line_text = line_path.read_text(encoding="utf-8")
    exception_text = exceptions_path.read_text(encoding="utf-8")
    assert "invoice_number" in line_text.splitlines()[0]
    assert "SS-M10" in line_text
    assert "line_total_mismatch" in exception_text

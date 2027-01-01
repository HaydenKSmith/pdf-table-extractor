"""CLI batch run over the generated invoice folder."""

from pathlib import Path

from openpyxl import load_workbook

from pdf_table_extractor.cli import main


def test_cli_extracts_folder_to_xlsx(invoice_dir, tmp_path, ocr_ready):
    output = tmp_path / "batch.xlsx"
    code = main(["extract", str(invoice_dir), "-o", str(output)])
    assert code == 0
    assert output.exists()
    workbook = load_workbook(output)
    items = list(workbook["Line Items"].iter_rows(min_row=2, values_only=True))
    # Three digital invoices: 4 + 3 + 2 lines. Scanned adds 3 more when OCR works.
    expected_min = 9
    assert len(items) >= expected_min
    if ocr_ready:
        assert len(items) == 12
    exceptions = list(workbook["Exceptions"].iter_rows(min_row=2, values_only=True))
    issues = {row[3] for row in exceptions if row[3]}
    assert "line_total_mismatch" in issues
    assert "invoice_total_mismatch" in issues


def test_cli_missing_input_returns_error(tmp_path):
    code = main(["extract", str(tmp_path / "missing"), "-o", str(tmp_path / "out.xlsx")])
    assert code == 2


def test_cli_csv_format(invoice_dir, tmp_path):
    output = tmp_path / "batch.csv"
    code = main(["extract", str(invoice_dir / "HPP-8812.pdf"), "-o", str(output), "--format", "csv"])
    assert code == 0
    assert output.exists()
    assert (tmp_path / "batch_exceptions.csv").exists()
    text = Path(output).read_text(encoding="utf-8")
    assert "HPP-8812" in text
    assert "CT-2416" in text

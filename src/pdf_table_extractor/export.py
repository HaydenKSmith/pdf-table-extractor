"""Write a batch result to Excel or CSV."""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

from pdf_table_extractor.models import (
    EXCEPTION_COLUMNS,
    LINE_ITEM_COLUMNS,
    BatchResult,
)

HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
HEADER_FONT = Font(color="FFFFFF", bold=True)
THIN = Border(
    left=Side(style="thin", color="D0D7E2"),
    right=Side(style="thin", color="D0D7E2"),
    top=Side(style="thin", color="D0D7E2"),
    bottom=Side(style="thin", color="D0D7E2"),
)
MONEY_COLUMNS = {"unit_price", "line_total"}
QTY_COLUMNS = {"qty"}


def _cell_value(value: object) -> object:
    if isinstance(value, Decimal):
        return float(value)
    return "" if value is None else value


def write_xlsx(result: BatchResult, path: str | Path) -> Path:
    """Write Line Items, Exceptions, and Summary sheets to one workbook."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    items_sheet = workbook.active
    items_sheet.title = "Line Items"
    _write_table(
        items_sheet,
        LINE_ITEM_COLUMNS,
        [item.as_row() for item in result.line_items],
    )

    exceptions_sheet = workbook.create_sheet("Exceptions")
    _write_table(
        exceptions_sheet,
        EXCEPTION_COLUMNS,
        [record.as_row() for record in result.exceptions],
    )

    summary = workbook.create_sheet("Summary")
    summary_rows = [
        ("Files processed", result.files_processed),
        ("Digital PDFs", result.digital_count),
        ("Scanned PDFs", result.scanned_count),
        ("Files that failed to open", result.failed_count),
        ("Line items", len(result.line_items)),
        ("Exceptions", len(result.exceptions)),
    ]
    summary["A1"] = "Metric"
    summary["B1"] = "Value"
    summary["A1"].font = HEADER_FONT
    summary["B1"].font = HEADER_FONT
    summary["A1"].fill = HEADER_FILL
    summary["B1"].fill = HEADER_FILL
    for index, (label, value) in enumerate(summary_rows, start=2):
        summary.cell(index, 1, label)
        summary.cell(index, 2, value)
    summary.column_dimensions["A"].width = 28
    summary.column_dimensions["B"].width = 14

    workbook.save(output)
    return output


def write_csv(result: BatchResult, path: str | Path) -> tuple[Path, Path]:
    """Write line items to ``path`` and exceptions to a sibling ``*_exceptions.csv``."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    exceptions_path = output.with_name(output.stem + "_exceptions.csv")

    _write_csv_rows(
        output,
        LINE_ITEM_COLUMNS,
        [item.as_row() for item in result.line_items],
    )
    _write_csv_rows(
        exceptions_path,
        EXCEPTION_COLUMNS,
        [record.as_row() for record in result.exceptions],
    )
    return output, exceptions_path


def _write_csv_rows(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: _csv_value(row.get(column)) for column in columns})


def _csv_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def _write_table(sheet, columns: list[str], rows: list[dict]) -> None:
    for col_index, name in enumerate(columns, start=1):
        cell = sheet.cell(1, col_index, name.replace("_", " ").title())
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
        cell.border = THIN

    for row_index, row in enumerate(rows, start=2):
        for col_index, name in enumerate(columns, start=1):
            value = _cell_value(row.get(name))
            cell = sheet.cell(row_index, col_index, value)
            cell.border = THIN
            cell.alignment = Alignment(vertical="center")
            if name in MONEY_COLUMNS and isinstance(value, float):
                cell.number_format = "#,##0.00"
            elif name in QTY_COLUMNS and isinstance(value, float):
                cell.number_format = "#,##0.##"

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{max(len(rows) + 1, 1)}"
    _autosize(sheet, columns, rows)


def _autosize(sheet, columns: list[str], rows: list[dict]) -> None:
    for col_index, name in enumerate(columns, start=1):
        longest = len(name.replace("_", " "))
        for row in rows:
            longest = max(longest, len(str(row.get(name) or "")))
        sheet.column_dimensions[get_column_letter(col_index)].width = min(max(longest + 2, 12), 42)

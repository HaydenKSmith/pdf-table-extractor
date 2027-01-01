"""Command-line interface for batch invoice extraction."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pdf_table_extractor import __version__
from pdf_table_extractor.export import write_csv, write_xlsx
from pdf_table_extractor.pipeline import extract_batch


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pdf-table-extractor",
        description=(
            "Extract line items from digital and scanned supplier invoice PDFs "
            "into a validated spreadsheet."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command")
    extract = sub.add_parser("extract", help="Extract invoices from a PDF or a folder of PDFs")
    extract.add_argument("input", help="PDF file or directory containing PDF invoices")
    extract.add_argument(
        "-o",
        "--output",
        default="extracted_invoices.xlsx",
        help="Output .xlsx or .csv path (default: extracted_invoices.xlsx)",
    )
    extract.add_argument(
        "--format",
        choices=("xlsx", "csv"),
        default=None,
        help="Output format. Defaults to the --output file extension.",
    )
    return parser


def _resolve_format(output: Path, explicit: str | None) -> str:
    if explicit:
        return explicit
    suffix = output.suffix.lower()
    if suffix == ".csv":
        return "csv"
    return "xlsx"


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 1

    output = Path(args.output)
    fmt = _resolve_format(output, args.format)
    if fmt == "xlsx" and output.suffix.lower() != ".xlsx":
        output = output.with_suffix(".xlsx")
    if fmt == "csv" and output.suffix.lower() != ".csv":
        output = output.with_suffix(".csv")

    try:
        result = extract_batch(args.input)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if fmt == "csv":
        line_path, exceptions_path = write_csv(result, output)
        written = f"{line_path} and {exceptions_path}"
    else:
        written = str(write_xlsx(result, output))

    print(
        f"Processed {result.files_processed} PDF(s): "
        f"{result.digital_count} digital, {result.scanned_count} scanned."
    )
    print(f"Line items: {len(result.line_items)}")
    print(f"Exceptions: {len(result.exceptions)}")
    print(f"Wrote {written}")
    return 0

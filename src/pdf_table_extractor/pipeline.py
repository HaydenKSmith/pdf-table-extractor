"""Run detection, extraction, and validation over one PDF or a folder of PDFs."""

from __future__ import annotations

from pathlib import Path

from pdf_table_extractor.detect import classify_pdf
from pdf_table_extractor.digital import extract_digital
from pdf_table_extractor.models import BatchResult, ExceptionRecord, FileExtraction, InvoiceHeader
from pdf_table_extractor.ocr import extract_scanned
from pdf_table_extractor.validate import validate_extraction


def collect_pdfs(input_path: str | Path) -> list[Path]:
    """Return PDF paths from a file or a directory (recursive), sorted by name."""
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input path does not exist: {path}")
    if path.is_file():
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"Input file is not a PDF: {path}")
        return [path]
    pdfs = sorted(p for p in path.rglob("*.pdf") if p.is_file())
    if not pdfs:
        raise FileNotFoundError(f"No PDF files found in {path}")
    return pdfs


def extract_file(path: str | Path) -> FileExtraction:
    """Classify one PDF, extract it, and attach validation issues."""
    pdf_path = Path(path)
    try:
        kind = classify_pdf(pdf_path)
    except Exception as exc:
        header_name = pdf_path.name
        extraction = FileExtraction(
            header=InvoiceHeader(source_file=header_name),
            exceptions=[
                ExceptionRecord(
                    source_file=header_name,
                    invoice_number="",
                    item="",
                    issue="extraction_failed",
                    detail=f"Could not open PDF: {exc}",
                )
            ],
            kind="",
        )
        return extraction

    if kind == "digital":
        extraction = extract_digital(pdf_path)
    else:
        extraction = extract_scanned(pdf_path)

    extraction.exceptions = validate_extraction(extraction)
    return extraction


def extract_batch(input_path: str | Path) -> BatchResult:
    """Process every PDF under ``input_path`` and return one combined result."""
    result = BatchResult()
    for pdf_path in collect_pdfs(input_path):
        extraction = extract_file(pdf_path)
        result.files_processed += 1
        if extraction.kind == "digital":
            result.digital_count += 1
        elif extraction.kind == "scanned":
            result.scanned_count += 1
        if any(record.issue == "extraction_failed" for record in extraction.exceptions):
            result.failed_count += 1
        result.headers.append(extraction.header)
        result.line_items.extend(extraction.line_items)
        result.exceptions.extend(extraction.exceptions)
    return result

"""OCR path for scanned invoices: rasterise pages, then read text with Tesseract.

System tools (not installed by pip):
- Tesseract OCR (`tesseract`)
- Poppler (`pdftoppm` / `pdftocairo`), used by pdf2image
"""

from __future__ import annotations

import shutil
from decimal import Decimal
from pathlib import Path

from pdf_table_extractor.models import ExceptionRecord, FileExtraction, LineItem
from pdf_table_extractor.parse import (
    line_items_from_ocr_rows,
    line_items_from_text,
    parse_header,
)

# 300 DPI is a practical default: sharp enough for invoice type, not huge.
OCR_DPI = 300
# Words whose vertical centres sit within this many pixels share a row.
ROW_Y_TOLERANCE = 18
# PSM 6 treats the page as a single uniform block, which keeps table rows intact.
TESSERACT_CONFIG = "--psm 6"


def ocr_dependencies_available() -> tuple[bool, str]:
    """Return whether Python packages and system binaries for OCR are present."""
    missing: list[str] = []

    try:
        import pytesseract  # noqa: F401
    except ImportError:
        missing.append("Python package pytesseract")

    try:
        import pdf2image  # noqa: F401
    except ImportError:
        missing.append("Python package pdf2image")

    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        missing.append("Python package Pillow")

    if shutil.which("tesseract") is None:
        missing.append("Tesseract OCR (tesseract)")
    if shutil.which("pdftoppm") is None and shutil.which("pdftocairo") is None:
        missing.append("Poppler (pdftoppm)")

    if missing:
        return False, "OCR is unavailable: " + ", ".join(missing)
    return True, ""


def extract_scanned(path: str | Path) -> FileExtraction:
    """OCR a scanned PDF. If dependencies are missing, return an exception record."""
    source = Path(path)
    available, reason = ocr_dependencies_available()
    header = parse_header("", source_file=source.name, method="ocr")

    if not available:
        return FileExtraction(
            header=header,
            exceptions=[
                ExceptionRecord(
                    source_file=source.name,
                    invoice_number="",
                    item="",
                    issue="ocr_unavailable",
                    detail=reason
                    + ". Install Tesseract and Poppler, then pip install the ocr extra.",
                )
            ],
            kind="scanned",
        )

    from pdf2image import convert_from_path
    import pytesseract
    from pytesseract import Output

    try:
        images = convert_from_path(str(source), dpi=OCR_DPI)
    except Exception as exc:  # pdf2image raises if Poppler cannot read the file
        return FileExtraction(
            header=header,
            exceptions=[
                ExceptionRecord(
                    source_file=source.name,
                    invoice_number="",
                    item="",
                    issue="ocr_failed",
                    detail=f"Could not rasterise PDF: {exc}",
                )
            ],
            kind="scanned",
        )

    pages_text: list[str] = []
    rows_by_page: list[tuple[int, list[dict]]] = []

    for page_number, image in enumerate(images, start=1):
        pages_text.append(
            pytesseract.image_to_string(image, config=TESSERACT_CONFIG) or ""
        )
        data = pytesseract.image_to_data(
            image, output_type=Output.DICT, config=TESSERACT_CONFIG
        )
        rows_by_page.append((page_number, group_words_into_rows(data)))

    full_text = "\n".join(pages_text)
    header = parse_header(full_text, source_file=source.name, method="ocr")

    line_items: list[LineItem] = []
    for page_number, rows in rows_by_page:
        from_rows = line_items_from_ocr_rows(rows, header, page_number)
        from_text = line_items_from_text(pages_text[page_number - 1], header, page_number)
        line_items.extend(_choose_line_items(from_rows, from_text))

    exceptions: list[ExceptionRecord] = []
    if not line_items:
        exceptions.append(
            ExceptionRecord(
                source_file=source.name,
                invoice_number=header.invoice_number,
                item="",
                issue="no_line_items",
                detail="OCR did not find a line-item table on this scanned invoice.",
            )
        )

    return FileExtraction(
        header=header,
        line_items=line_items,
        exceptions=exceptions,
        kind="scanned",
    )


def _consistent_line_count(items: list[LineItem]) -> int:
    """Count rows whose printed line total matches quantity × unit price."""
    count = 0
    for item in items:
        if item.qty is None or item.unit_price is None or item.line_total is None:
            continue
        expected = (item.qty * item.unit_price).quantize(Decimal("0.01"))
        if abs(expected - item.line_total) <= Decimal("0.01"):
            count += 1
    return count


def _choose_line_items(from_rows: list[LineItem], from_text: list[LineItem]) -> list[LineItem]:
    """Prefer the pass that recovered more arithmetically consistent lines."""
    row_score = (_consistent_line_count(from_rows), len(from_rows))
    text_score = (_consistent_line_count(from_text), len(from_text))
    return from_rows if row_score >= text_score else from_text


def group_words_into_rows(data: dict) -> list[dict]:
    """Cluster Tesseract word boxes into reading-order rows."""
    words: list[dict] = []
    count = len(data.get("text", []))
    for index in range(count):
        text = str(data["text"][index]).strip()
        if not text:
            continue
        try:
            confidence = float(data["conf"][index])
        except (TypeError, ValueError):
            confidence = -1
        # Tesseract uses -1 for non-word boxes (blocks, lines, pages).
        if confidence < 0:
            continue
        words.append(
            {
                "text": text,
                "left": int(data["left"][index]),
                "top": int(data["top"][index]),
                "width": int(data["width"][index]),
                "height": int(data["height"][index]),
            }
        )

    words.sort(key=lambda word: (word["top"], word["left"]))
    rows: list[dict] = []
    for word in words:
        centre_y = word["top"] + word["height"] / 2
        placed = False
        for row in rows:
            if abs(row["cy"] - centre_y) <= ROW_Y_TOLERANCE:
                row["words"].append(word)
                row["cy"] = (row["cy"] * (len(row["words"]) - 1) + centre_y) / len(row["words"])
                placed = True
                break
        if not placed:
            rows.append({"cy": centre_y, "words": [word]})

    for row in rows:
        row["words"].sort(key=lambda word: word["left"])
        row["text"] = " ".join(word["text"] for word in row["words"])

    rows.sort(key=lambda row: row["cy"])
    return rows

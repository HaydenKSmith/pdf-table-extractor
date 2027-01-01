#!/usr/bin/env python3
"""Generate fake supplier invoice PDFs used by the extractor and the test suite.

Digital invoices are drawn with ReportLab. One invoice is rasterised to an
image-only PDF so the OCR path can be exercised without a physical scanner.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "sample_data" / "invoices"

# Fictional suppliers and purchasing lines. Totals on CRF-1104 are wrong on
# purpose so the Exceptions sheet has something to show.
INVOICES = [
    {
        "filename": "NIS-24018.pdf",
        "supplier": "Northline Industrial Supply",
        "address": "1840 Warehouse Road, Columbus, OH 43215",
        "phone": "Purchasing desk: 614-555-0148",
        "invoice_number": "NIS-24018",
        "invoice_date": "2026-03-12",
        "bill_to": "Westfield Assembly Plant - Purchasing",
        "lines": [
            ("HB-M8-40", "Hex bolt M8 x 40 mm, zinc", "100", "ea", "0.18", "18.00"),
            ("NW-M8", "Nylon lock nut M8", "100", "ea", "0.07", "7.00"),
            ("FW-M8", "Flat washer M8, zinc", "200", "ea", "0.03", "6.00"),
            ("TH-M8", "Threaded rod M8 x 1 m", "10", "ea", "2.40", "24.00"),
        ],
        "invoice_total": "55.00",
    },
    {
        "filename": "HPP-8812.pdf",
        "supplier": "Harbor and Pine Packaging",
        "address": "22 Dock Street, Tacoma, WA 98402",
        "phone": "Orders: 253-555-0190",
        "invoice_number": "HPP-8812",
        "invoice_date": "2026-03-18",
        "bill_to": "Westfield Assembly Plant - Purchasing",
        "lines": [
            ("CT-2416", "Corrugated carton 24 x 16 x 12", "50", "ea", "1.25", "62.50"),
            ("PW-500", "Pallet wrap 500 mm x 300 m", "8", "rl", "9.80", "78.40"),
            ("LB-500", "Shipping label A6, pack of 500", "4", "pk", "6.50", "26.00"),
        ],
        "invoice_total": "166.90",
    },
    {
        "filename": "CRF-1104.pdf",
        "supplier": "Cedar Ridge Fasteners",
        "address": "90 Mill Lane, Erie, PA 16501",
        "phone": "Accounts: 814-555-0112",
        "invoice_number": "CRF-1104",
        "invoice_date": "2026-03-21",
        "bill_to": "Westfield Assembly Plant - Purchasing",
        "lines": [
            # Printed line total should be 54.00 (12 x 4.50).
            ("SS-M10", "Stainless set screw M10 x 20", "12", "ea", "4.50", "50.00"),
            ("CB-M6", "Carriage bolt M6 x 50, pack of 25", "6", "pk", "8.00", "48.00"),
        ],
        # Line totals as printed sum to 98.00; invoice total is also wrong.
        "invoice_total": "110.00",
    },
]

SCANNED_SOURCE = "HPP-8812.pdf"
SCANNED_FILENAME = "HPP-8812-scanned.pdf"


def write_invoice(path: Path, invoice: dict) -> None:
    """Draw one digital invoice PDF with a ruled line-item table."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=invoice["invoice_number"],
        author=invoice["supplier"],
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "SupplierName",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#1f3a5f"),
        spaceAfter=2,
    )
    body = ParagraphStyle(
        "InvoiceBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=14,
    )
    heading = ParagraphStyle(
        "InvoiceHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=colors.HexColor("#1f3a5f"),
        spaceBefore=8,
        spaceAfter=6,
    )

    story = [
        Paragraph(invoice["supplier"], title),
        Paragraph(invoice["address"], body),
        Paragraph(invoice["phone"], body),
        Paragraph("INVOICE", heading),
        Paragraph(f"Invoice Number: {invoice['invoice_number']}", body),
        Paragraph(f"Invoice Date: {invoice['invoice_date']}", body),
        Paragraph(f"Bill To: {invoice['bill_to']}", body),
        Spacer(1, 12),
    ]

    table_data = [["Item", "Description", "Qty", "Unit", "Unit Price", "Line Total"]]
    table_data.extend(list(line) for line in invoice["lines"])
    table = Table(
        table_data,
        colWidths=[1.15 * inch, 2.7 * inch, 0.55 * inch, 0.55 * inch, 0.95 * inch, 0.95 * inch],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6eef6")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b7c4d4")),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("ALIGN", (2, 0), (-1, 0), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f4f7fb")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 14))
    story.append(Paragraph(f"Invoice Total: {invoice['invoice_total']}", body))
    doc.build(story)


def rasterize_pdf(source: Path, dest: Path, dpi: int = 200) -> None:
    """Write an image-only PDF that looks like a flatbed scan of ``source``."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    images = _render_pages(source, dpi)
    rgb_pages = [image.convert("RGB") for image in images]
    first, rest = rgb_pages[0], rgb_pages[1:]
    first.save(
        dest,
        "PDF",
        resolution=float(dpi),
        save_all=True,
        append_images=rest,
    )


def _render_pages(source: Path, dpi: int):
    """Rasterise with pdf2image when available, otherwise call pdftoppm."""
    try:
        from pdf2image import convert_from_path

        return convert_from_path(str(source), dpi=dpi)
    except Exception:
        pass

    pdftoppm = shutil.which("pdftoppm")
    if pdftoppm is None:
        raise RuntimeError(
            "Cannot rasterise a scanned invoice: install Poppler (pdftoppm) "
            "or the pdf2image package."
        )

    from PIL import Image

    prefix = source.with_suffix("")
    subprocess.run(
        [pdftoppm, "-png", "-r", str(dpi), str(source), str(prefix)],
        check=True,
    )
    pages = sorted(source.parent.glob(source.stem + "-*.png"))
    images = [Image.open(page).copy() for page in pages]
    for page in pages:
        page.unlink(missing_ok=True)
    return images


def generate(output_dir: Path) -> list[Path]:
    """Write the digital invoices and one rasterised copy. Return written paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for invoice in INVOICES:
        path = output_dir / invoice["filename"]
        write_invoice(path, invoice)
        written.append(path)

    scanned = output_dir / SCANNED_FILENAME
    rasterize_pdf(output_dir / SCANNED_SOURCE, scanned)
    written.append(scanned)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate invoice PDFs for extraction.")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Directory for generated PDFs (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args(argv)
    paths = generate(args.output)
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

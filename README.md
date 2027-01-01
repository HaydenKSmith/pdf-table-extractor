# PDF Table Extractor

Turn supplier invoice PDFs into a clean spreadsheet of line items, with checks that catch totals that do not add up.

![Before and after: digital and scanned invoice PDFs, and the extracted line items, exceptions and summary](docs/images/before-after.png)

## Quick start on Windows

Python 3.10 or later is required ([python.org](https://www.python.org/downloads/)).

Double-click `run.bat` in the repository folder. It creates a virtual environment in `.venv`, installs the package, and extracts the sample invoices. The scanned invoice needs Tesseract and Poppler; without them it is listed on the Exceptions sheet and the digital invoices are still extracted.

When it finishes, open `output\invoices.xlsx`.

The rest of this README describes the project in detail, including manual setup for Windows, Linux and macOS.

Operations and purchasing teams often receive invoices as PDFs. Some files are digital (the text can be selected). Others are scans or photos saved as PDF. Staff retype the supplier, invoice number, date, and every line (item, description, quantity, unit, unit price, line total) into Excel. That work is slow, and a mistyped quantity or price can sit unnoticed until goods receipt or payment.

This project reads a folder of those PDFs, extracts the header fields and line-item table, writes one workbook (or CSV) for the batch, and lists problems on an **Exceptions** sheet.

## Before and after

| Before | After |
| --- | --- |
| Open each PDF and retype header fields and every line into Excel. | Point the tool at a file or folder. One command writes the batch. |
| Digital and scanned files need different handling, often by hand. | The tool detects a text layer. Digital files use pdfplumber. Scanned files use OCR when Tesseract and Poppler are installed. |
| Line totals and invoice totals are checked only if someone has time. | Each line is checked: line total = quantity × unit price. The sum of line totals is checked against the invoice total. Missing fields are listed. |
| Errors live in someone's notes, or nowhere. | Issues go to an Exceptions sheet with the file name, invoice number, item, and a short explanation. |

## How it works

1. **Collect PDFs** from a single file or a directory (subfolders included).
2. **Detect** digital vs scanned. If pdfplumber can read enough text, the file is treated as digital. Image-only PDFs are treated as scanned.
3. **Extract digital invoices** with [pdfplumber](https://github.com/jsvine/pdfplumber): page text for header fields, ruled tables for line items. If no table is found, the text is parsed line by line.
4. **Extract scanned invoices** with OCR: [pdf2image](https://github.com/Belval/pdf2image) (Poppler) rasterises each page, [pytesseract](https://github.com/madmaze/pytesseract) (Tesseract) reads the words, and columns are rebuilt from word positions.
5. **Normalise** every line to the same columns: source file, supplier, invoice number, invoice date, item, description, quantity, unit, unit price, line total, extraction method, page.
6. **Validate** missing fields, line-total arithmetic, and the invoice total.
7. **Write** one `.xlsx` workbook (Line Items, Exceptions, Summary) or a pair of CSV files.

OCR is optional. Digital invoices work with the core Python packages alone. If a scanned file is found and Tesseract or Poppler is missing, that file is recorded on the Exceptions sheet and the rest of the batch still runs.

## Project layout

```
pdf-table-extractor/
├── README.md
├── LICENSE
├── pyproject.toml
├── requirements.txt
├── requirements-ocr.txt
├── requirements-dev.txt
├── src/pdf_table_extractor/
│   ├── cli.py            Command-line interface
│   ├── pipeline.py       Batch loop: detect, extract, validate
│   ├── detect.py         Digital vs scanned
│   ├── digital.py        pdfplumber extraction
│   ├── ocr.py            Tesseract + pdf2image extraction
│   ├── parse.py          Headers, tables, and OCR rows → line items
│   ├── validate.py       Totals and missing-field checks
│   ├── export.py         Excel and CSV writers
│   ├── numbers.py        Money, quantity, and date parsing
│   └── models.py         Shared records
├── scripts/
│   └── generate_invoices.py
├── sample_data/invoices/ Generated invoice PDFs
├── tests/                pytest suite
└── .github/workflows/tests.yml
```

## Installation

Python 3.10 or newer is required.

```bash
git clone https://github.com/HaydenKSmith/pdf-table-extractor.git
cd pdf-table-extractor
python -m venv .venv
```

Activate the environment:

- Linux / macOS: `source .venv/bin/activate`
- Windows: `.venv\Scripts\activate`

Install the extractor:

```bash
pip install -e .
```

That is enough for digital PDFs. To read scanned invoices, install the OCR extra **and** the system tools below:

```bash
pip install -e ".[ocr]"
```

For development and tests (includes ReportLab, pytest, and the OCR Python packages):

```bash
pip install -e ".[dev]"
```

### OCR system dependencies

`pytesseract` and `pdf2image` are wrappers. They need Tesseract and Poppler on the machine.

**Linux (Debian / Ubuntu)**

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng poppler-utils
```

**macOS (Homebrew)**

```bash
brew install tesseract poppler
```

**Windows**

1. Install [Tesseract for Windows](https://github.com/UB-Mannheim/tesseract/wiki). Note the install folder (often `C:\Program Files\Tesseract-OCR`).
2. Install [Poppler for Windows](https://github.com/oschwartz10612/poppler-windows/releases) and add its `bin` directory to `PATH`.
3. If `tesseract` is not on `PATH`, set it before running:

```bat
set TESSDATA_PREFIX=C:\Program Files\Tesseract-OCR\tessdata
set PATH=C:\Program Files\Tesseract-OCR;%PATH%
```

Confirm both tools:

```bash
tesseract --version
pdftoppm -v
```

## Run

Extract the invoices that ship with the repository:

```bash
pdf-table-extractor extract sample_data/invoices -o output/invoices.xlsx
```

Or, without installing the console script:

```bash
python -m pdf_table_extractor extract sample_data/invoices -o output/invoices.xlsx
```

A single file works the same way:

```bash
pdf-table-extractor extract sample_data/invoices/NIS-24018.pdf -o output/nis.xlsx
```

CSV output writes the line-item file you name and a sibling `*_exceptions.csv`:

```bash
pdf-table-extractor extract sample_data/invoices -o output/invoices.csv --format csv
```

Typical console output:

```
Processed 4 PDF(s): 3 digital, 1 scanned.
Line items: 12
Exceptions: 2
Wrote output/invoices.xlsx
```

The two exceptions come from `CRF-1104.pdf`, which is generated with a wrong line total and a wrong invoice total so the Exceptions sheet is easy to inspect.

### Workbook sheets

**Line Items** — one row per invoice line, with header fields repeated so the sheet can be filtered or pivoted.

**Exceptions** — one row per problem:

| Issue | Meaning |
| --- | --- |
| `missing_field` | Supplier, invoice number, date, total, or a line field is empty. |
| `line_total_mismatch` | Printed line total ≠ quantity × unit price (tolerance 0.01). |
| `invoice_total_mismatch` | Printed invoice total ≠ sum of line totals. |
| `no_line_items` | No table rows were found. |
| `ocr_unavailable` | The PDF looks scanned, but Tesseract or Poppler is not installed. |
| `ocr_failed` | The PDF could not be rasterised or read. |
| `extraction_failed` | The file could not be opened as a PDF. |

**Summary** — counts of files, digital vs scanned, line items, and exceptions.

### Regenerating the invoice PDFs

The PDFs in `sample_data/invoices/` are produced by ReportLab. Three are digital. `HPP-8812-scanned.pdf` is a rasterised copy of the packaging invoice (image-only, no text layer).

```bash
pip install -e ".[dev]"
python scripts/generate_invoices.py
```

Rasterising needs Poppler (`pdftoppm`) or pdf2image.

The generated files use fictional suppliers (Northline Industrial Supply, Harbor and Pine Packaging, Cedar Ridge Fasteners) and a fictional bill-to site. They are not real invoices.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

Tests cover classification, header and table parsing, digital extraction, validation, Excel/CSV export, and the CLI. OCR tests are marked `@pytest.mark.ocr` and are skipped when Tesseract or Poppler is not installed. GitHub Actions installs both tools on Ubuntu and runs the full suite on Python 3.10 and 3.12.

## Known limitations

- **Layout.** Extraction expects a labelled invoice (invoice number, date, total) and a line-item table whose headings are close to Item, Description, Qty, Unit, Unit Price, and Line Total. Invoices that use a completely different structure, nested tables, or lines split across columns in unusual ways may need parser changes.
- **OCR quality.** Scans that are skewed, faint, stamped, handwritten, or low resolution will lose characters. Column rebuild depends on a readable heading row. Always review OCR rows before posting quantities or prices.
- **Language.** OCR uses Tesseract's default language (English unless you configure otherwise).
- **Totals.** The invoice-total check uses the printed line totals. Tax, freight, and discounts are not modelled. If those appear only in the footer, the invoice total will not match the sum of lines and will be flagged.
- **Pages.** Multi-page tables are read page by page. A table that continues without repeating the heading row on the next page may drop those continuation rows on the OCR path.
- **Protected files.** Password-protected PDFs are not supported.
- **Not a posting system.** The tool does not connect to accounting software. It produces a spreadsheet for a person to review, especially the Exceptions sheet.

## Related projects

- [excel-to-sql-pipeline](https://github.com/HaydenKSmith/excel-to-sql-pipeline): Load messy Excel workbooks into a validated SQLite or PostgreSQL database.
- [excel-report-automation](https://github.com/HaydenKSmith/excel-report-automation): Consolidate weekly site timesheets from several Excel workbooks into one validated master workbook.
- [outlook-calendar-to-excel](https://github.com/HaydenKSmith/outlook-calendar-to-excel): Refresh an Excel planning workbook from a shared Outlook calendar.

## License

MIT. See [LICENSE](LICENSE).

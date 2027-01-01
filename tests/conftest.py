"""Shared fixtures: generated invoices and OCR availability."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from generate_invoices import generate  # noqa: E402
from pdf_table_extractor.ocr import ocr_dependencies_available  # noqa: E402


@pytest.fixture(scope="session")
def invoice_dir(tmp_path_factory) -> Path:
    """Generate a fresh set of invoice PDFs for the test session."""
    output = tmp_path_factory.mktemp("invoices")
    generate(output)
    return output


@pytest.fixture(scope="session")
def ocr_ready() -> bool:
    available, _reason = ocr_dependencies_available()
    return available


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "ocr: tests that need Tesseract and Poppler",
    )


def pytest_collection_modifyitems(config, items):
    available, reason = ocr_dependencies_available()
    if available:
        return
    skip = pytest.mark.skip(reason=reason or "OCR dependencies are not installed")
    for item in items:
        if "ocr" in item.keywords:
            item.add_marker(skip)

"""Extract supplier invoice line items from digital and scanned PDFs."""

from pdf_table_extractor.pipeline import extract_batch

__version__ = "1.0.0"
__all__ = ["extract_batch", "__version__"]

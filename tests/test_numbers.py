"""Parsing helpers for money, quantity, and dates."""

from decimal import Decimal

from pdf_table_extractor.numbers import normalize_date, parse_decimal


def test_parse_decimal_plain_and_currency():
    assert parse_decimal("18.00") == Decimal("18.00")
    assert parse_decimal("$1,234.50") == Decimal("1234.50")
    assert parse_decimal("  7 ") == Decimal("7")


def test_parse_decimal_rejects_empty_and_text():
    assert parse_decimal("") is None
    assert parse_decimal(None) is None
    assert parse_decimal("n/a") is None


def test_normalize_date_iso_and_written():
    assert normalize_date("2026-03-12") == "2026-03-12"
    assert normalize_date("12 March 2026") == "2026-03-12"
    assert normalize_date("03/18/2026") == "2026-03-18"

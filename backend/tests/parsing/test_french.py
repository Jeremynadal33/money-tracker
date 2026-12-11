from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.parsing.french import (
    parse_euro_cents,
    parse_french_date,
    parse_french_decimal,
    parse_slash_date,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("11 décembre 2026", date(2026, 12, 11)),
        ("30 avr. 2024", date(2024, 4, 30)),
        ("25 sept. 2026", date(2026, 9, 25)),
        ("24 juil. 2026", date(2026, 7, 24)),
        ("05 déc. 2026", date(2026, 12, 5)),
        ("24 août 2026", date(2026, 8, 24)),
        ("1 mai 2025", date(2025, 5, 1)),
        ("01 Oct. 2024", date(2024, 10, 1)),
    ],
)
def test_parse_french_date(text: str, expected: date) -> None:
    assert parse_french_date(text) == expected


@pytest.mark.parametrize("text", ["2026-12-11", "11 foo 2026", "décembre 2026"])
def test_parse_french_date_rejects_invalid(text: str) -> None:
    with pytest.raises(ValueError):
        parse_french_date(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("58,21437", Decimal("58.21437")),
        ("11 734,62", Decimal("11734.62")),
        ("11 734,62", Decimal("11734.62")),
        ("1 000 000,00", Decimal("1000000.00")),
        ("-3,5", Decimal("-3.5")),
    ],
)
def test_parse_french_decimal(text: str, expected: Decimal) -> None:
    assert parse_french_decimal(text) == expected


def test_parse_french_decimal_rejects_invalid() -> None:
    with pytest.raises(ValueError):
        parse_french_decimal("abc")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("11 734,62 €", 1173462), ("300,00 €", 30000), ("0,05€", 5)],
)
def test_parse_euro_cents(text: str, expected: int) -> None:
    assert parse_euro_cents(text) == expected


def test_parse_euro_cents_rejects_sub_cent() -> None:
    with pytest.raises(ValueError):
        parse_euro_cents("1,005 €")


def test_parse_slash_date() -> None:
    assert parse_slash_date("02/04/2024") == date(2024, 4, 2)


def test_parse_slash_date_rejects_invalid() -> None:
    with pytest.raises(ValueError, match="dd/mm/yyyy"):
        parse_slash_date("2024-04-02")

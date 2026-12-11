"""Parse Inter Gestion "Relevé de situation" PDFs.

The position block (shares, holding, dates) is read from the PDF tables because
its text layout interleaves with the postal address; everything else is read
from the plain text.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

import pdfplumber

from money_tracker_backend.parsing.french import (
    parse_euro_cents,
    parse_french_date,
    parse_french_decimal,
)

_DATE = r"\d{1,2} [^\W\d_]+\.? \d{4}"
# Strict thousands groups, otherwise "Octobre 2026 47,18 €" yields "2026 47,18 €"
_AMOUNT = r"-?\d{1,3}(?:\s\d{3})*,\d{2} €"
_ROW_RE = re.compile(rf"^(?P<date>{_DATE}) (?P<label>.+?) (?P<amount>{_AMOUNT})$")


@dataclass(frozen=True)
class StatementLine:
    paid_on: date
    label: str
    amount_cents: int


@dataclass(frozen=True)
class Statement:
    statement_date: date
    subscription_number: str
    product: str
    shares: Decimal
    holding: str
    subscription_date: date
    enjoyment_date: date
    withdrawal_value_cents: int
    initial_subscription_cents: int
    cumulative_payments_cents: int
    total_withdrawals_cents: int | None
    dividends: list[StatementLine]
    payments: list[StatementLine]


def read_pdf(path: Path) -> tuple[str, list[list[str | None]]]:
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 1:
            raise ValueError(f"Expected a single page statement, got {len(pdf.pages)}")
        page = pdf.pages[0]
        rows = [row for table in page.extract_tables() for row in table]
        return page.extract_text(), rows


def parse_statement_pdf(path: Path) -> Statement:
    return parse_statement(*read_pdf(path))


def parse_statement(text: str, table_rows: list[list[str | None]]) -> Statement:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    position = _position_fields(table_rows)
    return Statement(
        statement_date=parse_french_date(_line_after(lines, "RELEVÉ DE SITUATION")),
        subscription_number=_search(r"SOUSCRIPTION N°\s*(\d+)", text),
        product=position["product"],
        shares=parse_french_decimal(position["Nombre de parts"]),
        holding=position["Détention"],
        subscription_date=parse_french_date(position["Date de souscription initiale"]),
        enjoyment_date=parse_french_date(position["Date de jouissance"]),
        withdrawal_value_cents=parse_euro_cents(
            _search(rf"Valeur de retrait à ce jour : ({_AMOUNT})", text)
        ),
        initial_subscription_cents=parse_euro_cents(
            _search(rf"Montant de la souscription initiale : ({_AMOUNT})", text)
        ),
        cumulative_payments_cents=parse_euro_cents(
            _search(
                rf"Montant cumulé des versements / réinvestissements : ({_AMOUNT})",
                text,
            )
        ),
        total_withdrawals_cents=_optional_amount(
            rf"Montant total des retraits :[ \t]*({_AMOUNT})?", text
        ),
        dividends=_section_rows(
            lines, start="Date du versement Objet Montant", end="VERSEMENTS"
        ),
        payments=_section_rows(lines, start="Date du versement Montant", end="Fait à"),
    )


def _position_fields(table_rows: list[list[str | None]]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for row in table_rows:
        key = (row[0] or "").replace("\n", " ").strip()
        value = (row[1] if len(row) > 1 else None) or ""
        if key.startswith("SCPI ") and not value:
            fields["product"] = key.removeprefix("SCPI ").strip()
        elif value:
            fields[key] = value.strip()
    expected = {
        "product",
        "Nombre de parts",
        "Détention",
        "Date de souscription initiale",
        "Date de jouissance",
    }
    if missing := expected - fields.keys():
        raise ValueError(f"Position fields not found in tables: {sorted(missing)}")
    return fields


def _line_after(lines: list[str], marker: str) -> str:
    index = lines.index(marker)
    return lines[index + 1]


def _search(pattern: str, text: str) -> str:
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"Pattern not found in statement: {pattern!r}")
    return match.group(1)


def _optional_amount(pattern: str, text: str) -> int | None:
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"Pattern not found in statement: {pattern!r}")
    return parse_euro_cents(match.group(1)) if match.group(1) else None


def _section_rows(lines: list[str], start: str, end: str) -> list[StatementLine]:
    rows: list[StatementLine] = []
    for line in lines[lines.index(start) + 1 :]:
        if line.startswith(end):
            return rows
        match = _ROW_RE.match(line)
        if not match:
            raise ValueError(f"Unexpected line in section {start!r}: {line!r}")
        rows.append(
            StatementLine(
                paid_on=parse_french_date(match["date"]),
                label=match["label"],
                amount_cents=parse_euro_cents(match["amount"]),
            )
        )
    raise ValueError(f"Section {start!r} has no end marker {end!r}")

"""Parse Abeille Vie "Relevé de situation" PDFs downloaded from the client area."""

import io
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

import pdfplumber
import pikepdf

from money_tracker_backend.parsing.french import (
    parse_euro_cents,
    parse_french_decimal,
    parse_slash_date,
)

_DATE = r"\d{2}/\d{2}/\d{4}"
_AMOUNT = r"-?\d{1,3}(?:\s\d{3})*,\d{2} ?€"
_DECIMAL = r"\d{1,3}(?:\s\d{3})*,\d+"
_MANAGEMENT_RE = re.compile(rf"^(?P<mode>Gestion .+?) : (?P<amount>{_AMOUNT})$")
_POSITION_RE = re.compile(
    rf"^(?P<name>.+?) (?P<date>{_DATE}) (?P<value>{_AMOUNT}) "
    rf"(?P<units>{_DECIMAL}) (?P<unit_value>{_DECIMAL}) ?€$"
)
_TOTAL_RE = re.compile(rf"^TOTAL (?P<amount>{_AMOUNT})$")


class UnsupportedDocumentError(ValueError):
    pass


@dataclass(frozen=True)
class Position:
    management_mode: str
    support: str
    valuation_date: date
    value_cents: int
    units: Decimal
    unit_value: Decimal


@dataclass(frozen=True)
class Statement:
    statement_date: date
    contract_name: str
    contract_number: str
    product_type: str
    effective_date: date
    surrender_value_cents: int
    net_premiums_cents: int
    unrealized_gain_cents: int
    advances_cents: int
    pending_payment_cents: int | None
    pending_payment_date: date | None
    positions: list[Position]


def read_pdf_text(path: Path) -> str:
    # The client area serves PDFs encrypted with an empty user password, which
    # pdfminer fails to open; qpdf (pikepdf) handles them.
    buffer = io.BytesIO()
    with pikepdf.open(path) as source:
        source.save(buffer)
    buffer.seek(0)
    with pdfplumber.open(buffer) as pdf:
        return "\n".join(page.extract_text() for page in pdf.pages)


def parse_statement_pdf(path: Path) -> Statement:
    return parse_statement(read_pdf_text(path))


def parse_statement(text: str) -> Statement:
    if "Abeille Vie" not in text or "RELEVE DE SITUATION" not in text:
        raise UnsupportedDocumentError("Not an Abeille Vie statement")
    contract = _search(r"Situation\(\*\) de votre adhésion (.+?) N° (\S+)", text)
    statement_date, surrender_value = _search(
        rf"Valeur de rachat\(1\)\(2\) au ({_DATE}) : ({_AMOUNT})", text
    )
    product_type, net_premiums = _search(
        rf"Type produit : (.+?) Cumul des primes versées restantes\(3\) : ({_AMOUNT})",
        text,
    )
    pending = re.search(
        rf"versement programmé de ({_DECIMAL}) euros dont la date d'effet est le\s+({_DATE})",
        text,
    )
    if pending is None and "versement programmé" in text:
        raise ValueError("Unreadable pending scheduled payment")
    positions = _positions(text)
    statement = Statement(
        statement_date=parse_slash_date(statement_date),
        contract_name=contract[0],
        contract_number=contract[1],
        product_type=product_type,
        effective_date=parse_slash_date(
            _search(rf"Date d'effet de l'adhésion : ({_DATE})", text)[0]
        ),
        surrender_value_cents=parse_euro_cents(surrender_value),
        net_premiums_cents=parse_euro_cents(net_premiums),
        unrealized_gain_cents=parse_euro_cents(
            _search(rf"Value latente depuis l'adhésion\(2\)\(4\) : ({_AMOUNT})", text)[
                0
            ]
        ),
        advances_cents=parse_euro_cents(
            _search(rf"Avances en cours \(intérêts compris\) : ({_AMOUNT})", text)[0]
        ),
        pending_payment_cents=parse_euro_cents(pending[1]) if pending else None,
        pending_payment_date=parse_slash_date(pending[2]) if pending else None,
        positions=positions,
    )
    _check_totals(text, statement)
    return statement


def _positions(text: str) -> list[Position]:
    positions: list[Position] = []
    mode: str | None = None
    for line in (line.strip() for line in text.splitlines()):
        if management := _MANAGEMENT_RE.match(line):
            mode = management["mode"]
        elif position := _POSITION_RE.match(line):
            if mode is None:
                raise ValueError(f"Position before any management mode: {line!r}")
            positions.append(
                Position(
                    management_mode=mode,
                    support=position["name"],
                    valuation_date=parse_slash_date(position["date"]),
                    value_cents=parse_euro_cents(position["value"]),
                    units=parse_french_decimal(position["units"]),
                    unit_value=parse_french_decimal(position["unit_value"]),
                )
            )
    if not positions:
        raise ValueError("No position found in the statement")
    return positions


def _check_totals(text: str, statement: Statement) -> None:
    """Fail loudly when a line was silently skipped by the patterns.

    Each displayed value is rounded to the cent, so sums may drift by up to
    half a cent per line.
    """
    expected = [statement.surrender_value_cents]
    expected += [
        parse_euro_cents(m["amount"])
        for line in text.splitlines()
        if (m := _TOTAL_RE.match(line.strip()))
    ]
    for value in expected:
        _check_sum(statement.positions, value, "All positions")
    for line in text.splitlines():
        if management := _MANAGEMENT_RE.match(line.strip()):
            _check_sum(
                [
                    p
                    for p in statement.positions
                    if p.management_mode == management["mode"]
                ],
                parse_euro_cents(management["amount"]),
                management["mode"],
            )


def _check_sum(positions: list[Position], expected_cents: int, label: str) -> None:
    total = sum(p.value_cents for p in positions)
    if abs(total - expected_cents) * 2 > len(positions):
        raise ValueError(
            f"{label} sum to {total} cents, expected {expected_cents} cents"
        )


def _search(pattern: str, text: str) -> tuple[str, ...]:
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"Pattern not found in statement: {pattern!r}")
    return match.groups()

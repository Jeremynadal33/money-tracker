"""Parse the Alderan "Attestation de détention" PDF generated from Falcon.

The page "Mon portefeuille" offers the button "Générer mon attestation de
détention". The PDF lists every share transaction; the cells wrap, so the text of
one operation is spread over the lines around its main line.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

import pdfplumber

from money_tracker_backend.parsing.french import (
    parse_french_decimal,
    parse_slash_date,
)

_DATE = r"\d{2}/\d{2}/\d{4}"
_DECIMAL = r"\d{1,3}(?:\s\d{3})*,\d+"
_INVESTMENT_TYPES = ("Pleine propriété", "Nue-propriété", "Usufruit")
_TYPES = "|".join(_INVESTMENT_TYPES)
_INVESTOR_RE = re.compile(r"^(ALDE\d+)$", re.MULTILINE)
_ATTESTED_RE = re.compile(rf"relative à vos investissements au ({_DATE})")
_SUMMARY_RE = re.compile(rf"^(?P<fund>.+?) (?P<type>{_TYPES}) (?P<shares>{_DECIMAL})$")
_OPERATION_RE = re.compile(
    rf"^(?P<fund>.+?) (?P<type>{_TYPES}) (?P<nature>.*?) ?(?P<sign>[+-]) ?"
    rf"(?P<shares>{_DECIMAL}) (?P<date>{_DATE}) (?P<enjoyment>{_DATE}|—)"
    rf" (?P<end>{_DATE}|—)$"
)
CO_SUBSCRIPTION = "Co-souscription"


class UnsupportedDocumentError(ValueError):
    pass


@dataclass(frozen=True)
class Operation:
    fund: str
    investment_type: str
    nature: str
    shares: Decimal
    transaction_date: date
    enjoyment_date: date | None
    is_co_subscription: bool


@dataclass(frozen=True)
class Holding:
    fund: str
    investment_type: str
    shares: Decimal


@dataclass(frozen=True)
class Attestation:
    investor_number: str
    attested_on: date
    holdings: list[Holding]
    operations: list[Operation]


def read_pdf_text(path: Path) -> str:
    with pdfplumber.open(path) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def parse_attestation_pdf(path: Path) -> Attestation:
    return parse_attestation(read_pdf_text(path))


def parse_attestation(text: str) -> Attestation:
    if "Attestation de détention" not in text or "Alderan" not in text:
        raise UnsupportedDocumentError("Not an Alderan holding attestation")
    investor = _INVESTOR_RE.search(text)
    attested = _ATTESTED_RE.search(text)
    if investor is None or attested is None:
        raise ValueError("Investor number or date not found in the attestation")
    lines = [line.strip() for line in text.splitlines()]
    attestation = Attestation(
        investor_number=investor[1],
        attested_on=parse_slash_date(attested[1]),
        holdings=_holdings(_section(lines, "Synthèse", "Détail")),
        operations=_operations(_section(lines, "Détail", "Pour faire valoir")),
    )
    _check_totals(attestation)
    return attestation


def _section(lines: list[str], start: str, end: str) -> list[str]:
    try:
        first = lines.index(start)
        last = next(
            index
            for index, line in enumerate(lines[first:], first)
            if line.startswith(end)
        )
    except (ValueError, StopIteration):
        raise ValueError(f"Section {start!r} not found in the attestation") from None
    return lines[first + 1 : last]


def _holdings(lines: list[str]) -> list[Holding]:
    holdings = [
        Holding(m["fund"], m["type"], parse_french_decimal(m["shares"]))
        for line in lines
        if (m := _SUMMARY_RE.match(line))
    ]
    if not holdings:
        raise ValueError("No holding found in the attestation summary")
    return holdings


def _operations(lines: list[str]) -> list[Operation]:
    operations = []
    window: list[str] = []
    for line in lines:
        match = _OPERATION_RE.match(line)
        if match is None:
            window.append(line)
            continue
        is_co_subscription = any(CO_SUBSCRIPTION in other for other in window)
        shares = parse_french_decimal(match["shares"])
        operations.append(
            Operation(
                fund=match["fund"],
                investment_type=match["type"],
                nature=CO_SUBSCRIPTION if is_co_subscription else match["nature"],
                shares=shares if match["sign"] == "+" else -shares,
                transaction_date=parse_slash_date(match["date"]),
                enjoyment_date=(
                    None
                    if match["enjoyment"] == "—"
                    else parse_slash_date(match["enjoyment"])
                ),
                is_co_subscription=is_co_subscription,
            )
        )
        window = []
    if not operations:
        raise ValueError("No operation found in the attestation detail")
    return operations


def _check_totals(attestation: Attestation) -> None:
    """Fail loudly when an operation line was silently skipped by the patterns."""
    for holding in attestation.holdings:
        total = sum(
            (
                operation.shares
                for operation in attestation.operations
                if operation.fund == holding.fund
            ),
            Decimal(0),
        )
        if total != holding.shares:
            raise ValueError(
                f"{holding.fund}: operations sum to {total} shares, "
                f"the summary says {holding.shares}"
            )

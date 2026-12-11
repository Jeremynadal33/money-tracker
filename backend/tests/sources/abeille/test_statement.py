from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.sources.abeille.statement import (
    Position,
    UnsupportedDocumentError,
    parse_statement,
)
from tests.sources.abeille.fixtures import STATEMENT_TEXT

MANDATE = "Gestion Sous Mandat Flornoy-Ferri - Equilibre"


def test_parse_statement_header() -> None:
    statement = parse_statement(STATEMENT_TEXT)

    assert statement.statement_date == date(2026, 12, 11)
    assert statement.contract_name == "PREMIUM EPARGNE ACTIVE"
    assert statement.contract_number == "D000000001"
    assert statement.product_type == "Assurance vie"
    assert statement.effective_date == date(2024, 4, 2)
    assert statement.surrender_value_cents == 1200002
    assert statement.net_premiums_cents == 1150000
    assert statement.unrealized_gain_cents == 50002
    assert statement.advances_cents == 0
    assert statement.pending_payment_cents == 19847
    assert statement.pending_payment_date == date(2026, 12, 10)


def test_parse_statement_positions_across_pages() -> None:
    positions = parse_statement(STATEMENT_TEXT).positions

    assert positions[0] == Position(
        management_mode="Gestion Libre",
        support="PHOENIX TOTAL DEC 3.22 EUR DEC 25 A",
        valuation_date=date(2026, 12, 10),
        value_cents=900000,
        units=Decimal("8.9153"),
        unit_value=Decimal("1009.5000"),
    )
    assert [(p.management_mode, p.support) for p in positions[1:]] == [
        ("Gestion Libre", "OFI INVEST ESG CREDIT BOND 1-3 R"),
        (MANDATE, "FF CAP 2031 C"),
        (MANDATE, "R CO VALOR C EUR"),
    ]


def test_parse_statement_without_pending_payment() -> None:
    text = STATEMENT_TEXT.replace("versement programmé de 198,47 euros", "")

    statement = parse_statement(text)

    assert statement.pending_payment_cents is None
    assert statement.pending_payment_date is None


def test_parse_statement_rejects_unreadable_pending_payment() -> None:
    text = STATEMENT_TEXT.replace("198,47 euros", "214 euros")

    with pytest.raises(ValueError, match="pending scheduled payment"):
        parse_statement(text)


def test_parse_statement_reads_unrealized_loss() -> None:
    text = STATEMENT_TEXT.replace("(2)(4) : 500,02 €", "(2)(4) : -500,02 €")

    assert parse_statement(text).unrealized_gain_cents == -50002


def test_parse_statement_tolerates_rounding_drift() -> None:
    text = STATEMENT_TEXT.replace("TOTAL 12 000,02 €", "TOTAL 12 000,03 €").replace(
        "au 11/12/2026 : 12 000,02 €", "au 11/12/2026 : 12 000,03 €"
    )

    assert parse_statement(text).surrender_value_cents == 1200003


def test_parse_statement_fails_when_a_position_is_missed() -> None:
    text = STATEMENT_TEXT.replace("FF CAP 2031 C 09/12/2026", "FF CAP 2031 C 9/12/2026")

    with pytest.raises(ValueError, match="sum to"):
        parse_statement(text)


def test_parse_statement_rejects_other_documents() -> None:
    with pytest.raises(UnsupportedDocumentError):
        parse_statement("Avis d'opération\nVersement libre")


def test_parse_statement_fails_on_missing_field() -> None:
    text = STATEMENT_TEXT.replace("Date d'effet de l'adhésion", "Autre")

    with pytest.raises(ValueError, match="Pattern not found"):
        parse_statement(text)

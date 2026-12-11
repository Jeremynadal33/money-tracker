from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.sources.inter_gestion.statement import (
    StatementLine,
    parse_statement,
)
from tests.sources.inter_gestion.fixtures import STATEMENT_TABLES, STATEMENT_TEXT


def test_parse_statement_header_and_amounts() -> None:
    statement = parse_statement(STATEMENT_TEXT, STATEMENT_TABLES)

    assert statement.statement_date == date(2026, 12, 11)
    assert statement.subscription_number == "10001"
    assert statement.product == "CRISTAL Life"
    assert statement.shares == Decimal("58.21437")
    assert statement.holding == "Pleine propriété"
    assert statement.subscription_date == date(2024, 4, 30)
    assert statement.enjoyment_date == date(2024, 10, 1)
    assert statement.withdrawal_value_cents == 1173462
    assert statement.initial_subscription_cents == 312000
    assert statement.cumulative_payments_cents == 964550
    assert statement.total_withdrawals_cents is None


def test_parse_statement_sections() -> None:
    statement = parse_statement(STATEMENT_TEXT, STATEMENT_TABLES)

    assert statement.dividends == [
        StatementLine(date(2026, 11, 25), "CRISTAL Life DIV Octobre 2026", 4718),
        StatementLine(date(2026, 10, 25), "CRISTAL Life DIV Septembre 2026", 4591),
    ]
    assert statement.payments == [
        StatementLine(date(2026, 12, 5), "Versement mensuel", 30000),
        StatementLine(date(2026, 11, 25), "Ré-investissement de dividendes", 4718),
    ]


def test_parse_statement_reads_total_withdrawals_when_present() -> None:
    text = STATEMENT_TEXT.replace(
        "Montant total des retraits :", "Montant total des retraits : 1 000,00 €"
    )
    assert parse_statement(text, STATEMENT_TABLES).total_withdrawals_cents == 100000


def test_parse_statement_fails_on_unexpected_section_line() -> None:
    text = STATEMENT_TEXT.replace("05 déc. 2026 Versement mensuel", "garbage")
    with pytest.raises(ValueError, match="Unexpected line"):
        parse_statement(text, STATEMENT_TABLES)


def test_parse_statement_fails_on_missing_position_field() -> None:
    tables = [row for row in STATEMENT_TABLES if row[0] != "Date de jouissance"]
    with pytest.raises(ValueError, match="Date de jouissance"):
        parse_statement(STATEMENT_TEXT, tables)


def test_parse_statement_fails_on_missing_amount() -> None:
    text = STATEMENT_TEXT.replace("Valeur de retrait à ce jour", "Autre")
    with pytest.raises(ValueError, match="Pattern not found"):
        parse_statement(text, STATEMENT_TABLES)

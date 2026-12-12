import json
from datetime import date

import pytest

from money_tracker_backend.sources.credit_agricole.synthesis import (
    Balance,
    UnsupportedDocumentError,
    parse_synthesis,
)
from tests.sources.credit_agricole.fixtures import SYNTHESIS, SYNTHESIS_JSON


def test_parse_synthesis_reads_every_family() -> None:
    balances = parse_synthesis(SYNTHESIS_JSON)

    assert [(b.family, b.product, b.balance_cents) for b in balances] == [
        ("COMPTES", "Compte de Dépôt", 123450),
        ("EPARGNE", "Livret A", 1840000),
        ("EPARGNE", "LDD Solidaire", 10007),
        ("PLACEMENTS", "Plan Epargne en Action", 500012),
        ("PLACEMENTS", "Compte espèce PEA", 0),
    ]
    assert balances[3] == Balance(
        family="PLACEMENTS",
        product_code="P004",
        product="Plan Epargne en Action",
        label="M. TEST PLAN EPARGNE EN ACTION",
        account_number="00000000004",
        currency="EUR",
        balance_cents=500012,
        valued_on=date(2026, 12, 11),
    )
    assert balances[0].valued_on is None
    assert balances[4].valued_on is None


def test_parse_synthesis_rejects_other_json() -> None:
    with pytest.raises(UnsupportedDocumentError):
        parse_synthesis(json.dumps({"hello": "world"}))


def test_parse_synthesis_rejects_non_json() -> None:
    with pytest.raises(UnsupportedDocumentError, match="Not JSON"):
        parse_synthesis("<html></html>")


def test_parse_synthesis_rejects_an_empty_summary() -> None:
    with pytest.raises(ValueError, match="No account"):
        parse_synthesis(
            json.dumps({**SYNTHESIS, "COMPTES": [], "EPARGNE": [], "PLACEMENTS": []})
        )

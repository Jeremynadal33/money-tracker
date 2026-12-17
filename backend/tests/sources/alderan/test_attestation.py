from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.sources.alderan.attestation import (
    CO_SUBSCRIPTION,
    UnsupportedDocumentError,
    parse_attestation,
)
from tests.sources.alderan.fixtures import ATTESTATION_TEXT, SOLO_OPERATIONS_TEXT


def test_parse_attestation() -> None:
    attestation = parse_attestation(ATTESTATION_TEXT)

    assert attestation.investor_number == "ALDE202601000001"
    assert attestation.attested_on == date(2026, 12, 17)
    assert [(h.fund, h.shares) for h in attestation.holdings] == [
        ("Comète", Decimal(80))
    ]
    (operation,) = attestation.operations
    assert operation.fund == "Comète"
    assert operation.investment_type == "Pleine propriété"
    assert operation.nature == CO_SUBSCRIPTION
    assert operation.is_co_subscription
    assert operation.shares == Decimal(80)
    assert operation.transaction_date == date(2026, 9, 30)
    assert operation.enjoyment_date == date(2027, 3, 1)


def test_operation_without_co_subscriber() -> None:
    (operation,) = parse_attestation(SOLO_OPERATIONS_TEXT).operations

    assert operation.nature == "Souscription"
    assert not operation.is_co_subscription


def test_reject_other_documents() -> None:
    with pytest.raises(UnsupportedDocumentError):
        parse_attestation("Relevé de situation Abeille Vie")


def test_fail_when_operations_do_not_add_up_to_the_summary() -> None:
    text = ATTESTATION_TEXT.replace("+ 80,00000", "+ 70,00000")

    with pytest.raises(ValueError, match="operations sum to 70"):
        parse_attestation(text)

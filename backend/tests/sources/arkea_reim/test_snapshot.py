import json
from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.models import FlowKind
from money_tracker_backend.sources.arkea_reim.snapshot import parse_snapshot
from tests.sources.arkea_reim.fixtures import ASSETS, HISTORY, SNAPSHOT


def test_parse_snapshot() -> None:
    snapshot = parse_snapshot(SNAPSHOT)

    assert snapshot.valued_on == date(2026, 12, 17)
    (holding,) = snapshot.holdings
    assert holding.product_name == "TRANSITIONS EUROPE"
    assert holding.units == Decimal(198)
    assert holding.unit_value == Decimal("183.6")
    assert holding.value_cents == 3_635_280
    (operation,) = snapshot.operations
    assert operation.kind == FlowKind.PAYMENT
    assert operation.amount_cents == 3_999_600
    assert operation.operation_date == date(2026, 10, 7)


def test_fail_on_an_unknown_operation() -> None:
    history = {"data": [{**HISTORY["data"][0], "type": "Distribution"}]}

    with pytest.raises(ValueError, match="Unknown financial operation"):
        parse_snapshot(json.dumps({"assets": ASSETS, "financial_history": history}))


def test_fail_when_the_value_does_not_match_the_units() -> None:
    assets = {"data": [{**ASSETS["data"][0], "total_value": 36000.0}]}

    with pytest.raises(ValueError, match="do not give"):
        parse_snapshot(json.dumps({"assets": assets, "financial_history": HISTORY}))

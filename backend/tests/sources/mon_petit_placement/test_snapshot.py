import json
from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.sources.mon_petit_placement.snapshot import (
    Position,
    parse_snapshot,
)
from tests.sources.mon_petit_placement.fixtures import (
    ACCOUNT_ID,
    ACCOUNT_PATH,
    responses,
)


def _content(**capital_overrides: object) -> str:
    bundle = {key: value for key, value in responses().items() if key != "/v1/me"}
    bundle[f"{ACCOUNT_PATH}/user_financial_capital"] = {
        **bundle[f"{ACCOUNT_PATH}/user_financial_capital"],
        **capital_overrides,
    }
    return json.dumps({"account": ACCOUNT_PATH, "responses": bundle})


def test_parse_snapshot_reads_account_state() -> None:
    snapshot = parse_snapshot(_content())

    assert snapshot.account_id == ACCOUNT_ID
    assert snapshot.account_reference == "MPP-000123"
    assert (snapshot.provider, snapshot.contract_type, snapshot.management_mode) == (
        "Assureur Test",
        "Contrat Test Vie",
        "Libre conseillé",
    )
    assert snapshot.effective_date == date(2023, 3, 15)
    assert snapshot.valued_on == date(2026, 12, 10)
    assert snapshot.value_cents == 300001
    assert snapshot.invested_cents == 270000
    assert snapshot.repurchased_cents == 150
    assert snapshot.gain_cents == 30151
    assert snapshot.performance_percent == Decimal("12.34")
    assert snapshot.annualized_performance_percent == Decimal("4.56")


def test_parse_snapshot_reads_positions_exactly() -> None:
    positions = parse_snapshot(_content()).positions

    assert positions[0] == Position(
        product_name="Fonds Alpha",
        product_slug="fonds-alpha-c",
        compartment="default",
        valued_on=date(2026, 12, 10),
        value_cents=200001,
        invested_cents=180000,
        repurchased_cents=0,
        units=Decimal("10.12345"),
        average_acquisition_price=Decimal("177.8"),
        performance_percent=Decimal("11.11"),
    )
    assert positions[1].performance_percent == Decimal("-1.25")


def test_parse_snapshot_rejects_positions_not_matching_the_total() -> None:
    with pytest.raises(ValueError, match="Positions sum to 300001 cents"):
        parse_snapshot(_content(amount=3100.01))


def test_parse_snapshot_rejects_sub_cent_amounts() -> None:
    with pytest.raises(ValueError, match="sub-cent"):
        parse_snapshot(_content(gain=1.005))


def test_parse_snapshot_reads_euro_funds_without_units() -> None:
    bundle = json.loads(_content())
    euro_fund = bundle["responses"][f"{ACCOUNT_PATH}/products_current_values"][1]
    del euro_fund["securityUnits"], euro_fund["averageAcquisitionAmount"]

    position = parse_snapshot(json.dumps(bundle)).positions[1]

    assert position.units is None
    assert position.average_acquisition_price is None

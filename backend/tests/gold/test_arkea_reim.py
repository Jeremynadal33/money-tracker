from datetime import date
from decimal import Decimal

from sqlmodel import Session, select

from money_tracker_backend.gold.builders import arkea_reim
from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.models import (
    AssetClass,
    FlowKind,
    GoldCashFlow,
    GoldContractSnapshot,
    GoldIssue,
    ReferenceAssetClass,
    ReferenceScpiPrice,
    SilverArkeaReimHolding,
    SilverArkeaReimOperation,
    SilverArkeaReimSnapshot,
)

TODAY = date(2026, 12, 17)


def _snapshot(session: Session) -> None:
    session.add(SilverArkeaReimSnapshot(id=1, bronze_document_id=1, valued_on=TODAY))
    session.add(
        SilverArkeaReimHolding(
            snapshot_id=1,
            product_id=2,
            product_code="TE",
            product_name="TRANSITIONS EUROPE",
            property_nature="fullownership",
            units=Decimal(198),
            unit_value=Decimal("183.6"),
            value_cents=3_635_280,
        )
    )
    session.add(
        SilverArkeaReimOperation(
            snapshot_id=1,
            product_id=2,
            product_name="TRANSITIONS EUROPE",
            operation_date=date(2026, 10, 7),
            label="Achat de parts nouvelles",
            kind=FlowKind.PAYMENT,
            amount_cents=3_999_600,
        )
    )
    session.add(
        ReferenceAssetClass(
            support="TRANSITIONS EUROPE",
            effective_from=date(2000, 1, 1),
            asset_class=AssetClass.REAL_ESTATE,
        )
    )
    session.add(
        ReferenceScpiPrice(
            product="TRANSITIONS EUROPE",
            effective_from=date(2026, 10, 7),
            subscription_price=Decimal(202),
            withdrawal_price=Decimal("183.6"),
            source="test",
        )
    )
    session.commit()


def test_build_contract(session: Session) -> None:
    _snapshot(session)

    (contract,) = arkea_reim.build(session)

    assert contract.key == "arkea_reim:TE"
    assert contract.opened_on == date(2026, 10, 7)
    assert contract.paid_in_cents == 3_999_600
    assert contract.latest.holdings[0].value_cents == 3_635_280
    assert contract.latest.holdings[0].scpi_shares == Decimal(198)


def test_rebuild_gold_values_the_shares_at_the_site_value(session: Session) -> None:
    _snapshot(session)

    rebuild_gold(session, today=TODAY)

    snapshot = session.exec(select(GoldContractSnapshot)).one()
    assert snapshot.value_cents == 3_635_280
    assert snapshot.purchase_value_cents == 3_999_600
    assert snapshot.invested_cents == 3_999_600
    assert session.exec(select(GoldCashFlow)).one().amount_cents == 3_999_600
    assert session.exec(select(GoldIssue)).all() == []

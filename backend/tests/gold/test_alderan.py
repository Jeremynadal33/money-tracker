from datetime import UTC, date, datetime
from decimal import Decimal

from sqlmodel import Session, select

from money_tracker_backend.gold.builders import alderan
from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.models import (
    AssetClass,
    FlowKind,
    GoldCashFlow,
    GoldContractSnapshot,
    GoldIssue,
    ReferenceAssetClass,
    ReferenceScpiPrice,
    SilverAlderanAttestation,
    SilverAlderanHolding,
    SilverAlderanOperation,
)

TODAY = date(2026, 12, 17)


def _attestation(session: Session, price: bool = True) -> None:
    session.add(
        SilverAlderanAttestation(
            id=1,
            bronze_document_id=1,
            investor_number="ALDE1",
            attested_on=TODAY,
        )
    )
    session.add(
        SilverAlderanHolding(
            attestation_id=1,
            fund="Comète",
            investment_type="Pleine propriété",
            shares=Decimal(80),
        )
    )
    session.add(
        SilverAlderanOperation(
            attestation_id=1,
            fund="Comète",
            investment_type="Pleine propriété",
            nature="Co-souscription",
            shares=Decimal(80),
            transaction_date=date(2026, 9, 30),
            enjoyment_date=date(2027, 3, 1),
            is_co_subscription=True,
        )
    )
    session.add(
        ReferenceAssetClass(
            support="Comète",
            effective_from=date(2000, 1, 1),
            asset_class=AssetClass.REAL_ESTATE,
        )
    )
    if price:
        session.add(
            ReferenceScpiPrice(
                product="Comète",
                effective_from=date(2026, 9, 30),
                subscription_price=Decimal(250),
                source="test",
            )
        )
    session.commit()


def test_build_contract_priced_from_references(session: Session) -> None:
    _attestation(session)

    (contract,) = alderan.build(session)

    assert contract.key == "alderan:ALDE1:Comète"
    assert contract.opened_on == date(2026, 9, 30)
    assert contract.paid_in_cents == 2_000_000
    assert contract.latest.holdings[0].scpi_shares == Decimal(80)
    assert contract.latest.invested_cents == 2_000_000
    assert [(f.kind, f.amount_cents) for f in contract.flows] == [
        (FlowKind.PAYMENT, 2_000_000)
    ]


def test_rebuild_gold_values_the_shares_at_the_amount_paid(session: Session) -> None:
    _attestation(session)

    rebuild_gold(session, today=datetime(2026, 12, 17, tzinfo=UTC).date())

    snapshot = session.exec(select(GoldContractSnapshot)).one()
    assert snapshot.value_cents == 2_000_000
    assert snapshot.purchase_value_cents == 2_000_000
    assert session.exec(select(GoldCashFlow)).one().amount_cents == 2_000_000
    assert {i.kind for i in session.exec(select(GoldIssue))} == {"missing_value"}


def test_missing_price_is_reported_without_flows(session: Session) -> None:
    _attestation(session, price=False)

    rebuild_gold(session, today=TODAY)

    assert session.exec(select(GoldCashFlow)).all() == []
    assert "missing_scpi_price" in {i.kind for i in session.exec(select(GoldIssue))}

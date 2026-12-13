from datetime import UTC, date, datetime
from decimal import Decimal

from sqlmodel import Session, select

from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.models import (
    AssetClass,
    FlowKind,
    FlowPrecision,
    GoldCashFlow,
    GoldContract,
    GoldContractReturn,
    GoldContractSnapshot,
    GoldDailyValue,
    GoldHolding,
    GoldIssue,
    ReferenceAssetClass,
    ReferenceScheduledPayment,
    ReferenceScpiPrice,
    ReturnMethod,
    SilverAbeillePosition,
    SilverAbeilleStatement,
    SilverCreditAgricoleBalance,
    SilverInterGestionDividend,
    SilverInterGestionPayment,
    SilverInterGestionStatement,
    SilverMonPetitPlacementAccount,
    SilverMonPetitPlacementPosition,
    Valuation,
)

TODAY = date(2026, 12, 12)


def _scpi(session: Session) -> None:
    statement = SilverInterGestionStatement(
        bronze_document_id=1,
        statement_date=date(2026, 12, 1),
        subscription_number="100",
        product="SCPI Test",
        shares=Decimal(10),
        holding="Pleine propriété",
        subscription_date=date(2025, 12, 1),
        enjoyment_date=date(2026, 3, 1),
        withdrawal_value_cents=180_000,
        initial_subscription_cents=200_000,
        cumulative_payments_cents=0,
        total_withdrawals_cents=None,
    )
    session.add(statement)
    session.flush()
    session.add(
        SilverInterGestionPayment(
            first_seen_statement_id=statement.id,
            subscription_number="100",
            paid_on=date(2026, 6, 1),
            label="Ré-investissement de dividendes",
            amount_cents=0,
        )
    )
    session.add(
        SilverInterGestionDividend(
            first_seen_statement_id=statement.id,
            subscription_number="100",
            paid_on=date(2026, 6, 25),
            label="DIV Mai 2026",
            amount_cents=1_000,
        )
    )
    session.add(
        ReferenceScpiPrice(
            product="SCPI Test",
            effective_from=date(2025, 1, 1),
            subscription_price=Decimal(220),
            source="s",
        )
    )


def _life_insurance(session: Session) -> None:
    for document_id, valued_on, invested in (
        (2, date(2026, 11, 1), 90_000),
        (5, date(2026, 12, 1), 100_000),
    ):
        account = SilverMonPetitPlacementAccount(
            bronze_document_id=document_id,
            account_id="acc",
            account_reference="ref",
            provider="Assureur",
            contract_type="Contrat Vie",
            management_mode="Libre",
            status="active",
            effective_date=date(2026, 1, 1),
            valued_on=valued_on,
            value_cents=invested + 5_000,
            invested_cents=invested,
            repurchased_cents=0,
            gain_cents=5_000,
            performance_percent=Decimal(5),
            annualized_performance_percent=Decimal("4.2"),
        )
        session.add(account)
        session.flush()
        session.add(
            SilverMonPetitPlacementPosition(
                account_snapshot_id=account.id,
                product_name="Fonds Actions",
                product_slug="fonds",
                compartment="default",
                valued_on=valued_on,
                value_cents=invested + 5_000,
                invested_cents=invested,
                repurchased_cents=0,
                units=None,
                average_acquisition_price=None,
                performance_percent=Decimal(5),
            )
        )
    session.add(
        ReferenceAssetClass(
            support="Fonds Actions",
            effective_from=date(2000, 1, 1),
            asset_class=AssetClass.EQUITIES,
        )
    )


def _abeille(session: Session) -> None:
    statement = SilverAbeilleStatement(
        bronze_document_id=3,
        statement_date=date(2026, 12, 1),
        contract_name="CONTRAT TEST",
        contract_number="A1",
        product_type="Assurance vie",
        effective_date=date(2026, 1, 1),
        surrender_value_cents=130_000,
        net_premiums_cents=120_000,
        unrealized_gain_cents=10_000,
        advances_cents=0,
        pending_payment_cents=None,
        pending_payment_date=None,
    )
    session.add(statement)
    session.flush()
    for support, value in (("Fonds A", 100_000), ("Fonds B", 30_000)):
        session.add(
            SilverAbeillePosition(
                statement_id=statement.id,
                management_mode="Libre",
                support=support,
                valuation_date=date(2026, 12, 1),
                value_cents=value,
                units=Decimal(1),
                unit_value=Decimal(1),
            )
        )
    session.add(
        ReferenceScheduledPayment(
            contract_key="abeille:A1",
            amount_cents=10_000,
            day_of_month=10,
            effective_from=date(2026, 1, 1),
        )
    )


def _bank(session: Session) -> None:
    session.add(
        SilverCreditAgricoleBalance(
            bronze_document_id=4,
            captured_at=datetime(2026, 12, 10, tzinfo=UTC),
            family="COMPTES",
            product_code="00001",
            product="Compte de Dépôt",
            label="TITULAIRE",
            account_number="999",
            currency="EUR",
            balance_cents=50_000,
            valued_on=None,
        )
    )


def _rebuilt(session: Session) -> Session:
    _scpi(session)
    _life_insurance(session)
    _abeille(session)
    _bank(session)
    session.commit()
    rebuild_gold(session, today=TODAY)
    return session


def _return(session: Session, key: str, valuation: Valuation) -> GoldContractReturn:
    return session.exec(
        select(GoldContractReturn).where(
            GoldContractReturn.contract_key == key,
            GoldContractReturn.valuation == valuation,
        )
    ).one()


def test_every_source_becomes_contracts(session: Session) -> None:
    _rebuilt(session)

    keys = set(session.exec(select(GoldContract.key)))

    assert keys == {
        "inter_gestion:100",
        "mon_petit_placement:acc",
        "abeille:A1",
        "credit_agricole:999:00001",
    }


def test_scpi_purchase_value_uses_the_share_price(session: Session) -> None:
    _rebuilt(session)

    snapshot = session.exec(
        select(GoldContractSnapshot).where(
            GoldContractSnapshot.contract_key == "inter_gestion:100"
        )
    ).one()

    assert (snapshot.value_cents, snapshot.purchase_value_cents) == (180_000, 220_000)


def test_scpi_return_is_the_distribution_yield(session: Session) -> None:
    _rebuilt(session)

    rates = {
        _return(session, "inter_gestion:100", valuation).annual_rate_percent
        for valuation in Valuation
    }

    assert rates == {Decimal("6.0")}


def test_provider_rate_is_kept_and_snapshot_growth_is_a_payment(
    session: Session,
) -> None:
    _rebuilt(session)

    rate = _return(session, "mon_petit_placement:acc", Valuation.WITHDRAWAL)
    flows = session.exec(
        select(GoldCashFlow).where(
            GoldCashFlow.contract_key == "mon_petit_placement:acc",
            GoldCashFlow.flow_date == date(2026, 12, 1),
        )
    ).all()

    assert (rate.annual_rate_percent, rate.method) == (
        Decimal("4.2"),
        ReturnMethod.PROVIDER,
    )
    assert [(f.amount_cents, f.asset_class) for f in flows] == [
        (10_000, AssetClass.EQUITIES)
    ]


def test_scheduled_payments_and_opening_gap_add_up_to_the_premiums(
    session: Session,
) -> None:
    _rebuilt(session)

    flows = session.exec(
        select(GoldCashFlow).where(GoldCashFlow.contract_key == "abeille:A1")
    ).all()
    scheduled = [f for f in flows if f.precision == FlowPrecision.SCHEDULED]

    assert sum(f.amount_cents for f in flows if f.kind == FlowKind.PAYMENT) == 120_000
    assert sum(f.amount_cents for f in scheduled) == 11 * 10_000
    assert {f.support for f in flows} == {"Fonds A", "Fonds B"}


def test_current_account_is_excluded_from_returns(session: Session) -> None:
    _rebuilt(session)

    rate = _return(session, "credit_agricole:999:00001", Valuation.WITHDRAWAL)

    assert rate.method == ReturnMethod.EXCLUDED


def test_unclassified_supports_are_reported(session: Session) -> None:
    _rebuilt(session)

    messages = {issue.message for issue in session.exec(select(GoldIssue))}

    assert "Support sans classe d'actif : Fonds A" in messages
    assert (
        session.exec(select(GoldHolding).where(GoldHolding.support == "Fonds A"))
        .one()
        .asset_class
        == AssetClass.UNCLASSIFIED
    )


def test_rebuild_replaces_the_previous_build(session: Session) -> None:
    _rebuilt(session)

    rebuild_gold(session, today=TODAY)

    days = session.exec(
        select(GoldDailyValue).where(GoldDailyValue.contract_key == "abeille:A1")
    ).all()
    assert len(days) == 12
    assert len(session.exec(select(GoldContract)).all()) == 4


def test_subscription_without_statement_is_valued_with_the_withdrawal_price(
    session: Session,
) -> None:
    from money_tracker_backend.models import SilverInterGestionSubscription

    session.add(
        SilverInterGestionSubscription(
            bronze_document_id=9,
            captured_at=datetime(2026, 12, 11, tzinfo=UTC),
            subscription_number="200",
            category="SCPI de rendement",
            product="SCPI Neuve",
            holding="Pleine propriété",
            scheduled_savings="Non",
            invested_cents=176_000,
            shares=Decimal(10),
            subscription_date=date(2026, 10, 1),
            enjoyment_date=None,
            has_statement=False,
        )
    )
    session.add(
        ReferenceScpiPrice(
            product="SCPI Neuve",
            effective_from=date(2026, 1, 1),
            subscription_price=Decimal(200),
            withdrawal_price=Decimal(170),
            source="s",
        )
    )
    session.commit()
    rebuild_gold(session, today=TODAY)

    snapshot = session.exec(select(GoldContractSnapshot)).one()

    assert (snapshot.value_cents, snapshot.purchase_value_cents) == (170_000, 200_000)

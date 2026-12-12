from collections import defaultdict
from datetime import date

from sqlmodel import Session, select

from money_tracker_backend.gold.drafts import (
    ContractDraft,
    FlowDraft,
    HoldingDraft,
    SnapshotDraft,
)
from money_tracker_backend.models import (
    Envelope,
    FlowKind,
    FlowPrecision,
    SilverInterGestionDividend,
    SilverInterGestionPayment,
    SilverInterGestionStatement,
    SilverInterGestionSubscription,
)

SOURCE = "inter_gestion"
PROVIDER = "Inter Gestion"
REINVESTMENT_LABEL = "investissement de dividendes"


def build(session: Session) -> list[ContractDraft]:
    statements = defaultdict(list)
    for statement in session.exec(select(SilverInterGestionStatement)):
        statements[statement.subscription_number].append(statement)
    pages = defaultdict(list)
    for line in session.exec(select(SilverInterGestionSubscription)):
        pages[line.subscription_number].append(line)
    payments = defaultdict(list)
    for payment in session.exec(select(SilverInterGestionPayment)):
        payments[payment.subscription_number].append(payment)
    dividends = defaultdict(list)
    for dividend in session.exec(select(SilverInterGestionDividend)):
        dividends[dividend.subscription_number].append(dividend)

    contracts = []
    for number in sorted(statements.keys() | pages.keys()):
        if statements[number]:
            contract = _from_statements(number, statements[number])
        else:
            contract = _from_pages(number, pages[number])
        product = contract.latest.holdings[0].support
        contract.flows += [
            _payment_flow(payment, product) for payment in payments[number]
        ]
        contract.flows += [
            FlowDraft(
                flow_date=dividend.paid_on,
                amount_cents=dividend.amount_cents,
                kind=FlowKind.DIVIDEND,
                precision=FlowPrecision.EXACT,
                support=product,
                label=dividend.label,
            )
            for dividend in dividends[number]
        ]
        contracts.append(contract)
    return contracts


def _contract(
    number: str, product: str, opened_on: date, snapshots: list[SnapshotDraft]
) -> ContractDraft:
    return ContractDraft(
        key=f"{SOURCE}:{number}",
        source=SOURCE,
        provider=PROVIDER,
        envelope=Envelope.SCPI,
        label=f"{product} · {number}",
        opened_on=opened_on,
        snapshots=snapshots,
    )


def _from_statements(
    number: str, rows: list[SilverInterGestionStatement]
) -> ContractDraft:
    latest = max(rows, key=lambda row: row.statement_date)
    contract = _contract(
        number,
        latest.product,
        latest.subscription_date,
        [
            SnapshotDraft(
                valued_on=row.statement_date,
                holdings=[
                    HoldingDraft(
                        support=row.product,
                        value_cents=row.withdrawal_value_cents,
                        invested_cents=_paid_in(row),
                        scpi_shares=row.shares,
                    )
                ],
                invested_cents=_paid_in(row),
            )
            for row in rows
        ],
    )
    contract.paid_in_cents = _paid_in(latest)
    contract.withdrawn_cents = latest.total_withdrawals_cents or 0
    contract.flows.append(
        FlowDraft(
            flow_date=latest.subscription_date,
            amount_cents=latest.initial_subscription_cents,
            kind=FlowKind.PAYMENT,
            precision=FlowPrecision.EXACT,
            support=latest.product,
            label="Souscription initiale",
        )
    )
    return contract


def _from_pages(
    number: str, rows: list[SilverInterGestionSubscription]
) -> ContractDraft:
    """A subscription without statement yet: the page gives shares and amount only."""
    latest = max(rows, key=lambda row: row.captured_at)
    by_day = {
        row.captured_at.date(): row for row in sorted(rows, key=lambda r: r.captured_at)
    }
    contract = _contract(
        number,
        latest.product,
        latest.subscription_date,
        [
            SnapshotDraft(
                valued_on=day,
                holdings=[
                    HoldingDraft(
                        support=row.product,
                        value_cents=None,
                        invested_cents=row.invested_cents,
                        scpi_shares=row.shares,
                    )
                ],
                invested_cents=row.invested_cents,
            )
            for day, row in by_day.items()
        ],
    )
    contract.paid_in_cents = latest.invested_cents
    contract.flows.append(
        FlowDraft(
            flow_date=latest.subscription_date,
            amount_cents=latest.invested_cents,
            kind=FlowKind.PAYMENT,
            precision=FlowPrecision.EXACT,
            support=latest.product,
            label="Souscription initiale",
        )
    )
    return contract


def _paid_in(row: SilverInterGestionStatement) -> int:
    return row.initial_subscription_cents + row.cumulative_payments_cents


def _payment_flow(payment: SilverInterGestionPayment, product: str) -> FlowDraft:
    reinvested = REINVESTMENT_LABEL in payment.label.lower()
    return FlowDraft(
        flow_date=payment.paid_on,
        amount_cents=payment.amount_cents,
        kind=FlowKind.REINVESTED_DIVIDEND if reinvested else FlowKind.PAYMENT,
        precision=FlowPrecision.EXACT,
        support=product,
        label=payment.label,
    )

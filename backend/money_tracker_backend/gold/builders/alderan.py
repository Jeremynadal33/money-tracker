from collections import defaultdict
from decimal import Decimal

from sqlmodel import Session, select

from money_tracker_backend.gold.drafts import (
    ContractDraft,
    FlowDraft,
    HoldingDraft,
    SnapshotDraft,
)
from money_tracker_backend.gold.references import References
from money_tracker_backend.models import (
    Envelope,
    FlowKind,
    FlowPrecision,
    SilverAlderanAttestation,
    SilverAlderanHolding,
    SilverAlderanOperation,
)

SOURCE = "alderan"
PROVIDER = "Alderan"


def build(session: Session) -> list[ContractDraft]:
    references = References.load(session)
    attestations = defaultdict(list)
    for attestation in session.exec(select(SilverAlderanAttestation)):
        attestations[attestation.investor_number].append(attestation)
    holdings = defaultdict(list)
    for holding in session.exec(select(SilverAlderanHolding)):
        holdings[holding.attestation_id].append(holding)
    operations = defaultdict(list)
    for operation in session.exec(select(SilverAlderanOperation)):
        operations[operation.attestation_id].append(operation)

    contracts = []
    for investor, rows in sorted(attestations.items()):
        rows.sort(key=lambda row: row.attested_on)
        funds = sorted({h.fund for row in rows for h in holdings[row.id]})
        for fund in funds:
            contracts.append(
                _contract(investor, fund, rows, holdings, operations, references)
            )
    return contracts


def _contract(
    investor: str,
    fund: str,
    attestations: list[SilverAlderanAttestation],
    holdings: dict[int, list[SilverAlderanHolding]],
    operations: dict[int, list[SilverAlderanOperation]],
    references: References,
) -> ContractDraft:
    def invested(rows: list[SilverAlderanOperation]) -> int | None:
        amounts = [_amount(row, references) for row in rows]
        return None if None in amounts else sum(amounts)

    def fund_operations(attestation_id: int) -> list[SilverAlderanOperation]:
        return [op for op in operations[attestation_id] if op.fund == fund]

    snapshots = []
    for attestation in attestations:
        shares = sum(
            (h.shares for h in holdings[attestation.id] if h.fund == fund), Decimal(0)
        )
        paid_in = invested(fund_operations(attestation.id))
        snapshots.append(
            SnapshotDraft(
                valued_on=attestation.attested_on,
                holdings=[
                    HoldingDraft(
                        support=fund,
                        value_cents=None,
                        invested_cents=paid_in,
                        scpi_shares=shares,
                    )
                ],
                invested_cents=paid_in,
            )
        )

    # An attestation lists every operation since the start: the latest one is enough
    latest_operations = sorted(
        fund_operations(attestations[-1].id), key=lambda op: op.transaction_date
    )
    flows = [
        FlowDraft(
            flow_date=operation.transaction_date,
            amount_cents=abs(amount),
            kind=FlowKind.PAYMENT if amount > 0 else FlowKind.WITHDRAWAL,
            precision=FlowPrecision.EXACT,
            support=fund,
            label=operation.nature,
        )
        for operation in latest_operations
        if (amount := _amount(operation, references))
    ]
    contract = ContractDraft(
        key=f"{SOURCE}:{investor}:{fund}",
        source=SOURCE,
        provider=PROVIDER,
        envelope=Envelope.SCPI,
        label=f"{fund} · {investor}",
        opened_on=latest_operations[0].transaction_date,
        snapshots=snapshots,
        flows=flows,
    )
    if len(flows) == len(latest_operations):
        contract.paid_in_cents = sum(
            f.amount_cents for f in flows if f.kind == FlowKind.PAYMENT
        )
        contract.withdrawn_cents = sum(
            f.amount_cents for f in flows if f.kind == FlowKind.WITHDRAWAL
        )
    return contract


def _amount(operation: SilverAlderanOperation, references: References) -> int | None:
    """The attestation gives shares only: the amount is priced from the references."""
    price = references.scpi_price(operation.fund, operation.transaction_date)
    if price is None:
        return None
    return round(operation.shares * price.subscription_price * 100)

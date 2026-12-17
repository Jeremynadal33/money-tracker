from collections import defaultdict
from decimal import Decimal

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
    SilverArkeaReimHolding,
    SilverArkeaReimOperation,
    SilverArkeaReimSnapshot,
)

SOURCE = "arkea_reim"
PROVIDER = "Arkéa REIM"
_PAID_IN = (FlowKind.PAYMENT, FlowKind.REINVESTED_DIVIDEND)


def build(session: Session) -> list[ContractDraft]:
    snapshots = sorted(
        session.exec(select(SilverArkeaReimSnapshot)), key=lambda row: row.valued_on
    )
    holdings = defaultdict(list)
    for holding in session.exec(select(SilverArkeaReimHolding)):
        holdings[holding.snapshot_id].append(holding)
    operations = defaultdict(list)
    for operation in session.exec(select(SilverArkeaReimOperation)):
        operations[operation.snapshot_id].append(operation)

    products = {
        (h.product_code, h.product_name) for rows in holdings.values() for h in rows
    }
    return [
        _contract(code, name, snapshots, holdings, operations)
        for code, name in sorted(products)
    ]


def _contract(
    code: str,
    name: str,
    snapshots: list[SilverArkeaReimSnapshot],
    holdings: dict[int, list[SilverArkeaReimHolding]],
    operations: dict[int, list[SilverArkeaReimOperation]],
) -> ContractDraft:
    def of_product(
        rows: list[SilverArkeaReimOperation],
    ) -> list[SilverArkeaReimOperation]:
        return sorted(
            (row for row in rows if row.product_name == name),
            key=lambda row: row.operation_date,
        )

    drafts = []
    for snapshot in snapshots:
        owned = [h for h in holdings[snapshot.id] if h.product_code == code]
        if not owned:
            continue
        paid_in = sum(
            op.amount_cents
            for op in of_product(operations[snapshot.id])
            if op.kind in _PAID_IN
        )
        drafts.append(
            SnapshotDraft(
                valued_on=snapshot.valued_on,
                holdings=[
                    HoldingDraft(
                        support=name,
                        value_cents=sum(h.value_cents for h in owned),
                        invested_cents=paid_in,
                        scpi_shares=sum((h.units for h in owned), Decimal(0)),
                    )
                ],
                invested_cents=paid_in,
            )
        )

    # Each snapshot lists the whole history: the latest one is enough for the flows
    history = of_product(operations[snapshots[-1].id])
    flows = [
        FlowDraft(
            flow_date=operation.operation_date,
            amount_cents=operation.amount_cents,
            kind=operation.kind,
            precision=FlowPrecision.EXACT,
            support=name,
            label=operation.label,
        )
        for operation in history
    ]
    return ContractDraft(
        key=f"{SOURCE}:{code}",
        source=SOURCE,
        provider=PROVIDER,
        envelope=Envelope.SCPI,
        label=name.title(),
        opened_on=history[0].operation_date if history else drafts[0].valued_on,
        snapshots=drafts,
        flows=flows,
        paid_in_cents=sum(f.amount_cents for f in flows if f.kind in _PAID_IN),
        withdrawn_cents=sum(
            f.amount_cents for f in flows if f.kind == FlowKind.WITHDRAWAL
        ),
    )

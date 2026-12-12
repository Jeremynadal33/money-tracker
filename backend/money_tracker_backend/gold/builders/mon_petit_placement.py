from collections import defaultdict
from datetime import date
from itertools import pairwise

from sqlmodel import Session, select

from money_tracker_backend.gold.allocation import split_cents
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
    SilverMonPetitPlacementAccount,
    SilverMonPetitPlacementPosition,
)

SOURCE = "mon_petit_placement"
PROVIDER = "Mon Petit Placement"


def build(session: Session) -> list[ContractDraft]:
    positions = defaultdict(list)
    for position in session.exec(select(SilverMonPetitPlacementPosition)):
        positions[position.account_snapshot_id].append(position)
    accounts = defaultdict(list)
    for account in session.exec(select(SilverMonPetitPlacementAccount)):
        accounts[account.account_id].append(account)

    contracts = []
    for account_id, rows in sorted(accounts.items()):
        rows.sort(key=lambda row: row.valued_on)
        latest = rows[-1]
        contracts.append(
            ContractDraft(
                key=f"{SOURCE}:{account_id}",
                source=SOURCE,
                provider=PROVIDER,
                envelope=Envelope.LIFE_INSURANCE,
                label=latest.contract_type,
                insurer=latest.provider,
                opened_on=latest.effective_date,
                snapshots=[_snapshot(row, positions[row.id]) for row in rows],
                flows=_flows_between_snapshots(rows, positions),
                paid_in_cents=latest.invested_cents,
                withdrawn_cents=latest.repurchased_cents,
                provider_rate_percent=latest.annualized_performance_percent,
            )
        )
    return contracts


def _snapshot(
    account: SilverMonPetitPlacementAccount,
    positions: list[SilverMonPetitPlacementPosition],
) -> SnapshotDraft:
    return SnapshotDraft(
        valued_on=account.valued_on,
        holdings=[
            HoldingDraft(
                support=position.product_name,
                value_cents=position.value_cents,
                invested_cents=position.invested_cents,
            )
            for position in positions
        ],
        invested_cents=account.invested_cents,
    )


def _flows_between_snapshots(
    rows: list[SilverMonPetitPlacementAccount],
    positions: dict[int, list[SilverMonPetitPlacementPosition]],
) -> list[FlowDraft]:
    """Payments and withdrawals made between two snapshots, dated on the second.

    The account totals give the amount; it is split over the supports whose
    invested amount grew, so that arbitrations between supports cancel out.
    """
    flows = []
    for previous, current in pairwise(rows):
        paid = current.invested_cents - previous.invested_cents
        withdrawn = current.repurchased_cents - previous.repurchased_cents
        before = {p.product_name: p.invested_cents for p in positions[previous.id]}
        growth = {
            p.product_name: p.invested_cents - before.get(p.product_name, 0)
            for p in positions[current.id]
        }
        if paid > 0:
            flows += _split(paid, growth, FlowKind.PAYMENT, current.valued_on)
        if withdrawn > 0:
            flows.append(
                FlowDraft(
                    flow_date=current.valued_on,
                    amount_cents=withdrawn,
                    kind=FlowKind.WITHDRAWAL,
                    precision=FlowPrecision.INFERRED,
                )
            )
    return flows


def _split(
    amount: int, growth: dict[str, int], kind: FlowKind, flow_date: date
) -> list[FlowDraft]:
    grown = {support: delta for support, delta in growth.items() if delta > 0}
    if not grown:
        return [
            FlowDraft(flow_date, amount, kind, FlowPrecision.INFERRED, support=None)
        ]
    return [
        FlowDraft(flow_date, part, kind, FlowPrecision.INFERRED, support=support)
        for support, part in split_cents(amount, grown).items()
        if part
    ]

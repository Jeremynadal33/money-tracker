"""What each source builder hands over, before the steps shared by all sources."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from money_tracker_backend.models import Envelope, FlowKind, FlowPrecision


@dataclass
class HoldingDraft:
    support: str
    # None when the source gives no value: SCPI subscriptions without statement
    value_cents: int | None
    invested_cents: int | None = None
    scpi_shares: Decimal | None = None


@dataclass
class SnapshotDraft:
    valued_on: date
    holdings: list[HoldingDraft]
    invested_cents: int | None = None


@dataclass
class FlowDraft:
    flow_date: date
    amount_cents: int
    kind: FlowKind
    precision: FlowPrecision
    support: str | None = None
    label: str | None = None


@dataclass
class ContractDraft:
    key: str
    source: str
    provider: str
    envelope: Envelope
    label: str
    snapshots: list[SnapshotDraft]
    insurer: str | None = None
    opened_on: date | None = None
    flows: list[FlowDraft] = field(default_factory=list)
    # Total paid in and taken out according to the source, on the last snapshot.
    # None when the source does not track payments (bank balances).
    paid_in_cents: int | None = None
    withdrawn_cents: int = 0
    provider_rate_percent: Decimal | None = None

    @property
    def latest(self) -> SnapshotDraft:
        return max(self.snapshots, key=lambda snapshot: snapshot.valued_on)

    @property
    def valued_on(self) -> date:
        return self.latest.valued_on

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from sqlmodel import Session, select

from money_tracker_backend.models import (
    AssetClass,
    ReferenceAssetClass,
    ReferenceSavingsRate,
    ReferenceScheduledAllocation,
    ReferenceScheduledPayment,
    ReferenceScpiPrice,
)
from money_tracker_backend.reference.periods import in_effect


@dataclass
class ScheduledPayment:
    payment: ReferenceScheduledPayment
    allocations: dict[str, int] = field(default_factory=dict)


@dataclass
class References:
    asset_classes: dict[str, list[ReferenceAssetClass]]
    scpi_prices: dict[str, list[ReferenceScpiPrice]]
    savings_rates: dict[str, list[ReferenceSavingsRate]]
    scheduled_payments: dict[str, list[ScheduledPayment]]

    @classmethod
    def load(cls, session: Session) -> "References":
        allocations = defaultdict(dict)
        for allocation in session.exec(select(ReferenceScheduledAllocation)):
            # Percents become integer weights in basis points for split_cents
            allocations[allocation.payment_id][allocation.support] = int(
                allocation.percent * 100
            )
        scheduled = defaultdict(list)
        for payment in session.exec(select(ReferenceScheduledPayment)):
            scheduled[payment.contract_key].append(
                ScheduledPayment(payment, allocations[payment.id])
            )
        return cls(
            asset_classes=_by(session, ReferenceAssetClass, "support"),
            scpi_prices=_by(session, ReferenceScpiPrice, "product"),
            savings_rates=_by(session, ReferenceSavingsRate, "product"),
            scheduled_payments=scheduled,
        )

    def asset_class(self, support: str, on: date) -> AssetClass:
        row = in_effect(self.asset_classes.get(support, []), on)
        return row.asset_class if row else AssetClass.UNCLASSIFIED

    def scpi_price(self, product: str, on: date) -> ReferenceScpiPrice | None:
        return in_effect(self.scpi_prices.get(product, []), on)


def _by(session: Session, model: type, attribute: str) -> dict[str, list]:
    grouped = defaultdict(list)
    for row in session.exec(select(model)):
        grouped[getattr(row, attribute)].append(row)
    return grouped

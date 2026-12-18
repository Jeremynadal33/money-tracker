"""Read side of the gold layer: totals, breakdowns and series for an owner.

Gold stays at 100 % of each contract; the owner's share is applied here.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlmodel import Session, select

from money_tracker_backend.loans import Installment, Schedule
from money_tracker_backend.models import (
    ContractOwnership,
    FlowKind,
    FlowPrecision,
    GoldCashFlow,
    GoldContract,
    GoldContractReturn,
    GoldContractSnapshot,
    GoldDailyValue,
    GoldHolding,
    Owner,
    ReferenceLoan,
    ReturnMethod,
    Valuation,
)
from money_tracker_backend.reference.ownership import shares_in_effect

HOUSEHOLD = "household"
_HUNDRED = Decimal(100)
UNCOVERED_METHODS = (ReturnMethod.UNKNOWN, ReturnMethod.EXCLUDED)


class Ownership:
    """Share of each contract held by an owner, or by the household (100 %)."""

    def __init__(self, session: Session, owner: str) -> None:
        self.household = owner == HOUSEHOLD
        self.owner_id = None if self.household else int(owner)
        default = session.exec(select(Owner).where(Owner.is_default)).first()
        self.default_owner_id = default.id if default else None
        self.rows: dict[str, list[ContractOwnership]] = defaultdict(list)
        for row in session.exec(select(ContractOwnership)):
            self.rows[row.contract_key].append(row)

    def share(self, contract_key: str, on: date) -> Decimal:
        """Fraction of the contract, between 0 and 1."""
        if self.household:
            return Decimal(1)
        rows = self.rows.get(contract_key)
        if not rows:
            return Decimal(1 if self.owner_id == self.default_owner_id else 0)
        for row in shares_in_effect(rows, on):
            if row.owner_id == self.owner_id:
                return row.share_percent / _HUNDRED
        return Decimal(0)


def scaled(amount: int, share: Decimal) -> int:
    return int((amount * share).to_integral_value())


@dataclass
class ContractView:
    contract: GoldContract
    share: Decimal
    value_cents: int
    invested_cents: int | None
    rate_percent: Decimal | None
    method: ReturnMethod
    holdings: list[GoldHolding]


def contract_views(
    session: Session, owner: str, valuation: Valuation
) -> list[ContractView]:
    ownership = Ownership(session, owner)
    latest = {}
    for snapshot in session.exec(select(GoldContractSnapshot)):
        current = latest.get(snapshot.contract_key)
        if current is None or snapshot.valued_on > current.valued_on:
            latest[snapshot.contract_key] = snapshot
    returns = {
        row.contract_key: row
        for row in session.exec(
            select(GoldContractReturn).where(GoldContractReturn.valuation == valuation)
        )
    }
    holdings = defaultdict(list)
    for holding in session.exec(select(GoldHolding)):
        snapshot = latest.get(holding.contract_key)
        if snapshot and holding.valued_on == snapshot.valued_on:
            holdings[holding.contract_key].append(holding)

    views = []
    for contract in session.exec(select(GoldContract).order_by(GoldContract.key)):
        share = ownership.share(contract.key, contract.valued_on)
        if share == 0:
            continue
        snapshot = latest[contract.key]
        value = (
            snapshot.purchase_value_cents
            if valuation == Valuation.PURCHASE
            else snapshot.value_cents
        )
        rate = returns[contract.key]
        views.append(
            ContractView(
                contract=contract,
                share=share,
                value_cents=scaled(value, share),
                invested_cents=(
                    None
                    if snapshot.invested_cents is None
                    else scaled(snapshot.invested_cents, share)
                ),
                rate_percent=rate.annual_rate_percent,
                method=rate.method,
                holdings=holdings[contract.key],
            )
        )
    return views


@dataclass
class LoanView:
    loan: ReferenceLoan
    schedule: Schedule
    share: Decimal
    outstanding_cents: int
    remaining_interest_cents: int
    next_installment: Installment | None


def loan_key(loan: ReferenceLoan) -> str:
    return f"loan:{loan.loan_key}"


def _loan_schedules(session: Session) -> list[Schedule]:
    return [
        Schedule(loan)
        for loan in session.exec(
            select(ReferenceLoan).order_by(
                ReferenceLoan.loan_key, ReferenceLoan.effective_from
            )
        )
    ]


def loan_views(session: Session, owner: str, today: date) -> list[LoanView]:
    """Loans of an owner, already released on the given day."""
    ownership = Ownership(session, owner)
    views = []
    for schedule in _loan_schedules(session):
        share = ownership.share(loan_key(schedule.loan), today)
        if share == 0 or schedule.loan.effective_from > today:
            continue
        views.append(
            LoanView(
                loan=schedule.loan,
                schedule=schedule,
                share=share,
                outstanding_cents=scaled(schedule.balance_on(today), share),
                remaining_interest_cents=scaled(
                    schedule.remaining_interest_cents(today), share
                ),
                next_installment=schedule.next_installment(today),
            )
        )
    return views


def liabilities(views: list[LoanView]) -> int:
    return sum(view.outstanding_cents for view in views)


def holding_value(holding: GoldHolding, valuation: Valuation) -> int:
    if valuation == Valuation.PURCHASE:
        return holding.purchase_value_cents
    return holding.value_cents


@dataclass
class Group:
    key: str
    value_cents: int = 0
    invested_cents: int = 0
    _weighted_rate: Decimal = Decimal(0)
    _covered_cents: int = 0
    _rated_universe_cents: int = 0

    def add(self, value: int, view: ContractView, invested: int | None = None) -> None:
        self.value_cents += value
        if invested is not None:
            self.invested_cents += invested
        if view.method == ReturnMethod.EXCLUDED:
            return
        self._rated_universe_cents += value
        if view.method not in UNCOVERED_METHODS and view.rate_percent is not None:
            self._weighted_rate += view.rate_percent * value
            self._covered_cents += value

    @property
    def rate_percent(self) -> Decimal | None:
        if self._covered_cents <= 0:
            return None
        return (self._weighted_rate / self._covered_cents).quantize(Decimal("0.01"))

    @property
    def coverage_percent(self) -> Decimal | None:
        if self._rated_universe_cents <= 0:
            return None
        return (
            Decimal(self._covered_cents) * _HUNDRED / self._rated_universe_cents
        ).quantize(Decimal("0.1"))


def breakdown(views: list[ContractView], by: str, valuation: Valuation) -> list[Group]:
    """Groups by provider, envelope or asset class, largest first.

    Asset classes split each contract along its supports and give every
    support the rate of its contract: an approximation, the sources having
    no annualized return per support.
    """
    groups: dict[str, Group] = {}
    for view in views:
        if by == "asset_class":
            for holding in view.holdings:
                key = holding.asset_class.value
                group = groups.setdefault(key, Group(key))
                group.add(scaled(holding_value(holding, valuation), view.share), view)
        else:
            key = getattr(view.contract, by)
            group = groups.setdefault(str(key), Group(str(key)))
            group.add(view.value_cents, view, view.invested_cents)
    return sorted(groups.values(), key=lambda group: group.value_cents, reverse=True)


def total(views: list[ContractView]) -> Group:
    group = Group("total")
    for view in views:
        group.add(view.value_cents, view, view.invested_cents)
    return group


def history(
    session: Session, owner: str, valuation: Valuation, group_by: str | None
) -> list[dict]:
    """Daily total, split by provider or envelope when asked, with the invested sum."""
    ownership = Ownership(session, owner)
    contracts = {c.key: c for c in session.exec(select(GoldContract))}
    schedules = _loan_schedules(session)
    days: dict[date, dict] = {}
    for row in session.exec(select(GoldDailyValue).order_by(GoldDailyValue.day)):
        share = ownership.share(row.contract_key, row.day)
        if share == 0:
            continue
        value = (
            row.purchase_value_cents
            if valuation == Valuation.PURCHASE
            else row.value_cents
        )
        point = days.setdefault(
            row.day,
            {"day": row.day, "value_cents": 0, "invested_cents": 0, "groups": {}},
        )
        point["value_cents"] += scaled(value, share)
        if row.invested_cents is not None:
            point["invested_cents"] += scaled(row.invested_cents, share)
        if group_by:
            key = str(getattr(contracts[row.contract_key], group_by))
            point["groups"][key] = point["groups"].get(key, 0) + scaled(value, share)
    for day, point in days.items():
        point["liabilities_cents"] = sum(
            scaled(
                schedule.balance_on(day), ownership.share(loan_key(schedule.loan), day)
            )
            for schedule in schedules
        )
        point["net_cents"] = point["value_cents"] - point["liabilities_cents"]
    return list(days.values())


def contributions(
    session: Session, owner: str, period: str, group_by: str
) -> list[dict]:
    """Money paid in per month or year, split by provider or asset class."""
    ownership = Ownership(session, owner)
    contracts = {c.key: c for c in session.exec(select(GoldContract))}
    periods: dict[str, dict] = {}
    for flow in session.exec(
        select(GoldCashFlow).where(GoldCashFlow.kind == FlowKind.PAYMENT)
    ):
        share = ownership.share(flow.contract_key, flow.flow_date)
        if share == 0:
            continue
        key = (
            flow.flow_date.strftime("%Y-%m")
            if period == "month"
            else str(flow.flow_date.year)
        )
        amount = scaled(flow.amount_cents, share)
        bucket = periods.setdefault(
            key, {"period": key, "total_cents": 0, "estimated_cents": 0, "groups": {}}
        )
        bucket["total_cents"] += amount
        if flow.precision != FlowPrecision.EXACT:
            bucket["estimated_cents"] += amount
        group = (
            flow.asset_class.value
            if group_by == "asset_class"
            else contracts[flow.contract_key].provider
        )
        bucket["groups"][group] = bucket["groups"].get(group, 0) + amount
    return [periods[key] for key in sorted(periods)]

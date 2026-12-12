from datetime import date

from money_tracker_backend.gold.drafts import (
    ContractDraft,
    FlowDraft,
    HoldingDraft,
    SnapshotDraft,
)
from money_tracker_backend.gold.flows import (
    allocate_to_supports,
    gap_flows,
    scheduled_flows,
)
from money_tracker_backend.gold.references import ScheduledPayment
from money_tracker_backend.models import (
    Envelope,
    FlowKind,
    FlowPrecision,
    ReferenceScheduledPayment,
)


def _contract(
    paid_in: int | None, flows: list[FlowDraft] | None = None
) -> ContractDraft:
    return ContractDraft(
        key="test:1",
        source="test",
        provider="Test",
        envelope=Envelope.LIFE_INSURANCE,
        label="Contrat",
        opened_on=date(2026, 1, 15),
        snapshots=[SnapshotDraft(date(2026, 4, 20), [HoldingDraft("Fonds", 1000)])],
        flows=flows or [],
        paid_in_cents=paid_in,
    )


def _scheduled(amount: int = 100, **allocations: int) -> ScheduledPayment:
    payment = ReferenceScheduledPayment(
        contract_key="test:1",
        amount_cents=amount,
        day_of_month=10,
        effective_from=date(2026, 1, 15),
    )
    return ScheduledPayment(payment, allocations)


def test_scheduled_payments_run_monthly_up_to_the_snapshot() -> None:
    flows = scheduled_flows(_contract(None), [_scheduled()])

    assert [flow.flow_date for flow in flows] == [
        date(2026, 2, 10),
        date(2026, 3, 10),
        date(2026, 4, 10),
    ]
    assert {flow.precision for flow in flows} == {FlowPrecision.SCHEDULED}


def test_months_with_an_exact_payment_are_not_scheduled_again() -> None:
    exact = FlowDraft(date(2026, 3, 5), 100, FlowKind.PAYMENT, FlowPrecision.EXACT)

    flows = scheduled_flows(_contract(None, [exact]), [_scheduled()])

    assert date(2026, 3, 10) not in [flow.flow_date for flow in flows]


def test_scheduled_payments_follow_their_allocation() -> None:
    [first, *_] = [scheduled_flows(_contract(None), [_scheduled(100, a=7500, b=2500)])]

    assert {(f.support, f.amount_cents) for f in first[:2]} == {("a", 75), ("b", 25)}


def test_gap_with_scheduled_payments_is_the_opening_payment() -> None:
    contract = _contract(1000)
    contract.flows = scheduled_flows(contract, [_scheduled()])

    [gap] = gap_flows(contract, has_scheduled=True)

    assert (gap.flow_date, gap.amount_cents) == (date(2026, 1, 15), 700)
    assert gap.precision == FlowPrecision.INFERRED


def test_gap_without_history_is_spread_monthly() -> None:
    flows = gap_flows(_contract(900), has_scheduled=False)

    assert [flow.flow_date for flow in flows] == [
        date(2026, 1, 15),
        date(2026, 2, 15),
        date(2026, 3, 15),
    ]
    assert sum(flow.amount_cents for flow in flows) == 900


def test_bank_balances_have_no_gap() -> None:
    assert gap_flows(_contract(None), has_scheduled=False) == []


def test_flows_without_support_are_split_like_the_holdings() -> None:
    flow = FlowDraft(date(2026, 1, 1), 100, FlowKind.PAYMENT, FlowPrecision.INFERRED)

    allocated = allocate_to_supports([flow], {"a": 3, "b": 1})

    assert {(f.support, f.amount_cents) for f in allocated} == {("a", 75), ("b", 25)}

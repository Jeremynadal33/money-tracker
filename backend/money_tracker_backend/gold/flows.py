"""Complete the flows given by a source so that they add up to what it reports."""

from datetime import date

from money_tracker_backend.gold.allocation import split_cents
from money_tracker_backend.gold.drafts import ContractDraft, FlowDraft
from money_tracker_backend.gold.references import ScheduledPayment
from money_tracker_backend.models import FlowKind, FlowPrecision

PAID_IN_KINDS = (FlowKind.PAYMENT, FlowKind.REINVESTED_DIVIDEND)


def scheduled_flows(
    contract: ContractDraft, scheduled: list[ScheduledPayment]
) -> list[FlowDraft]:
    """Monthly payments of the scheduled payments, up to the last snapshot.

    A month that already has an exact payment from the source is left out.
    """
    exact_months = {
        _month(flow.flow_date)
        for flow in contract.flows
        if flow.kind == FlowKind.PAYMENT and flow.precision == FlowPrecision.EXACT
    }
    flows = []
    for item in scheduled:
        payment = item.payment
        end = min(payment.effective_to or contract.valued_on, contract.valued_on)
        year, month = payment.effective_from.year, payment.effective_from.month
        while True:
            day = date(year, month, payment.day_of_month)
            if day > end:
                break
            if day >= payment.effective_from and (year, month) not in exact_months:
                flows += _allocated(
                    FlowDraft(
                        flow_date=day,
                        amount_cents=payment.amount_cents,
                        kind=FlowKind.PAYMENT,
                        precision=FlowPrecision.SCHEDULED,
                        label="Versement programmé",
                    ),
                    item.allocations,
                )
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return flows


def gap_flows(contract: ContractDraft, has_scheduled: bool) -> list[FlowDraft]:
    """Flows standing for what the source reports but does not list.

    With a scheduled payment, the gap is taken for the opening payment and
    dated on the opening; otherwise it is spread monthly from the opening up
    to the first known flow, or to the last snapshot.
    """
    if contract.paid_in_cents is None:
        return []
    start = contract.opened_on or min(s.valued_on for s in contract.snapshots)
    known_in = sum(f.amount_cents for f in contract.flows if f.kind in PAID_IN_KINDS)
    known_out = sum(
        f.amount_cents for f in contract.flows if f.kind == FlowKind.WITHDRAWAL
    )
    flows = []
    paid_gap = contract.paid_in_cents - known_in
    if paid_gap > 0:
        if has_scheduled:
            flows.append(_inferred(start, paid_gap, FlowKind.PAYMENT))
        else:
            dates = [f.flow_date for f in contract.flows if f.kind in PAID_IN_KINDS]
            end = min(dates) if dates else contract.valued_on
            flows += _spread_monthly(paid_gap, start, end)
    withdrawn_gap = contract.withdrawn_cents - known_out
    if withdrawn_gap > 0:
        flows.append(_inferred(contract.valued_on, withdrawn_gap, FlowKind.WITHDRAWAL))
    return flows


def allocate_to_supports(
    flows: list[FlowDraft], weights: dict[str, int]
) -> list[FlowDraft]:
    """Give a support to the flows without one, like the contract's holdings."""
    allocated = []
    for flow in flows:
        if flow.support is not None or not weights:
            allocated.append(flow)
        else:
            allocated += _allocated(flow, weights)
    return allocated


def _allocated(flow: FlowDraft, weights: dict[str, int]) -> list[FlowDraft]:
    if not weights or sum(weights.values()) <= 0:
        return [flow]
    return [
        FlowDraft(
            flow.flow_date,
            part,
            flow.kind,
            flow.precision,
            support=support,
            label=flow.label,
        )
        for support, part in split_cents(flow.amount_cents, weights).items()
        if part
    ]


def _inferred(flow_date: date, amount: int, kind: FlowKind) -> FlowDraft:
    return FlowDraft(
        flow_date, amount, kind, FlowPrecision.INFERRED, label="Estimé (écart)"
    )


def _spread_monthly(amount: int, start: date, end: date) -> list[FlowDraft]:
    months = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(date(year, month, min(start.day, 28)))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    # The first known flow or the snapshot closes the period: its month is excluded
    if len(months) > 1:
        months = months[:-1]
    parts = split_cents(amount, {day.isoformat(): 1 for day in months})
    return [
        _inferred(date.fromisoformat(day), part, FlowKind.PAYMENT)
        for day, part in parts.items()
        if part
    ]


def _month(day: date) -> tuple[int, int]:
    return day.year, day.month

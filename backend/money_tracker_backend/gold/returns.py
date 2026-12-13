"""Past annualized return of a contract since its opening."""

import math
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from money_tracker_backend.gold.drafts import FlowDraft
from money_tracker_backend.models import (
    Envelope,
    FlowKind,
    FlowPrecision,
    ReferenceSavingsRate,
    ReturnMethod,
)
from money_tracker_backend.reference.periods import in_effect

_DAYS_PER_YEAR = 365.0
_MONTHS_PER_YEAR = 12
_INFLOW_KINDS = (FlowKind.PAYMENT, FlowKind.REINVESTED_DIVIDEND)


def xirr(cash_flows: Sequence[tuple[date, float]]) -> float | None:
    """Yearly rate that brings the dated cash flows to a zero net present value.

    Money put in is negative, money taken out (and the final value) positive.
    Returns None when no rate solves it: one-signed flows, or no solution in range.
    """
    if not any(a < 0 for _, a in cash_flows) or not any(a > 0 for _, a in cash_flows):
        return None
    start = min(day for day, _ in cash_flows)
    timed = [
        ((day - start).days / _DAYS_PER_YEAR, amount) for day, amount in cash_flows
    ]

    def npv(rate: float) -> float:
        return sum(amount / (1 + rate) ** years for years, amount in timed)

    low, high = -0.9999, 10.0
    if npv(low) * npv(high) > 0:
        return None
    # NPV decreases with the rate for an invest-then-collect profile: bisection is
    # slower than Newton but cannot diverge
    for _ in range(200):
        middle = (low + high) / 2
        if npv(low) * npv(middle) <= 0:
            high = middle
        else:
            low = middle
        if high - low < 1e-10:
            break
    rate = (low + high) / 2
    return rate if math.isfinite(rate) else None


def flows_return(
    flows: list[FlowDraft], valued_on: date, final_value_cents: int
) -> tuple[Decimal | None, ReturnMethod]:
    cash_flows: list[tuple[date, float]] = []
    for flow in flows:
        sign = -1 if flow.kind in _INFLOW_KINDS else 1
        cash_flows.append((flow.flow_date, sign * flow.amount_cents))
    if not cash_flows:
        return None, ReturnMethod.UNKNOWN
    cash_flows.append((valued_on, float(final_value_cents)))
    rate = xirr(cash_flows)
    if rate is None:
        return None, ReturnMethod.UNKNOWN
    precisions = {flow.precision for flow in flows}
    if precisions == {FlowPrecision.EXACT}:
        method = ReturnMethod.XIRR
    elif FlowPrecision.EXACT in precisions or FlowPrecision.SCHEDULED in precisions:
        method = ReturnMethod.XIRR_ESTIMATED
    else:
        method = ReturnMethod.APPROX
    return _percent(rate), method


def distribution_return(
    flows: list[FlowDraft],
) -> tuple[Decimal | None, ReturnMethod]:
    """Yearly yield of a monthly-distributing contract (SCPI).

    Each dividend is compared with the capital paid in before it was paid, then
    the monthly ratios are averaged and annualized. Exit prices and fees are left
    out: they say nothing of what the shares distribute. None until a dividend exists.
    """
    ratios = []
    for dividend in (flow for flow in flows if flow.kind == FlowKind.DIVIDEND):
        capital = sum(
            flow.amount_cents
            for flow in flows
            if flow.kind in _INFLOW_KINDS and flow.flow_date < dividend.flow_date
        )
        if capital > 0:
            ratios.append(dividend.amount_cents / capital)
    if not ratios:
        return None, ReturnMethod.UNKNOWN
    return _percent(sum(ratios) / len(ratios) * _MONTHS_PER_YEAR), (
        ReturnMethod.DISTRIBUTION
    )


def savings_rate_return(
    rates: list[ReferenceSavingsRate], start: date, end: date
) -> Decimal | None:
    """Rates averaged over the days of the period; the current rate for a single day."""
    if end <= start:
        current = in_effect(rates, end)
        return current.rate_percent if current else None
    total, days = Decimal(0), 0
    day = start
    while day < end:
        rate = in_effect(rates, day)
        if rate is None:
            return None
        total += rate.rate_percent
        days += 1
        day = date.fromordinal(day.toordinal() + 1)
    return (total / days).quantize(Decimal("0.0001"))


def is_excluded(envelope: Envelope) -> bool:
    return envelope == Envelope.CURRENT_ACCOUNT


def _percent(rate: float) -> Decimal:
    return Decimal(str(round(rate * 100, 4)))

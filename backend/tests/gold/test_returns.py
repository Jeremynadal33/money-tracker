from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.gold.drafts import FlowDraft
from money_tracker_backend.gold.returns import (
    distribution_return,
    flows_return,
    savings_rate_return,
    xirr,
)
from money_tracker_backend.models import (
    FlowKind,
    FlowPrecision,
    ReferenceSavingsRate,
    ReturnMethod,
)


def test_xirr_of_a_single_year() -> None:
    rate = xirr([(date(2025, 1, 1), -1000.0), (date(2026, 1, 1), 1100.0)])

    assert rate == pytest.approx(0.10, abs=1e-6)


def test_xirr_matches_the_spreadsheet_reference_case() -> None:
    # Example from the XIRR documentation of spreadsheet software: 37.34 %
    flows = [
        (date(2008, 1, 1), -10000.0),
        (date(2008, 3, 1), 2750.0),
        (date(2008, 10, 30), 4250.0),
        (date(2009, 2, 15), 3250.0),
        (date(2009, 4, 1), 2750.0),
    ]

    assert xirr(flows) == pytest.approx(0.373363, abs=1e-5)


def test_xirr_needs_both_signs() -> None:
    assert xirr([(date(2025, 1, 1), -1000.0)]) is None


def _payment(precision: FlowPrecision) -> FlowDraft:
    return FlowDraft(date(2025, 1, 1), 100_000, FlowKind.PAYMENT, precision)


def test_exact_flows_give_an_exact_xirr() -> None:
    rate, method = flows_return(
        [_payment(FlowPrecision.EXACT)], date(2026, 1, 1), 110_000
    )

    assert method == ReturnMethod.XIRR
    assert rate == Decimal("10.0")


def test_inferred_flows_only_give_an_approximation() -> None:
    _, method = flows_return(
        [_payment(FlowPrecision.INFERRED)], date(2026, 1, 1), 110_000
    )

    assert method == ReturnMethod.APPROX


def test_dividends_count_as_money_taken_out() -> None:
    dividend = FlowDraft(
        date(2026, 1, 1), 10_000, FlowKind.DIVIDEND, FlowPrecision.EXACT
    )

    rate, _ = flows_return(
        [_payment(FlowPrecision.EXACT), dividend], date(2026, 1, 1), 100_000
    )

    assert rate == Decimal("10.0")


def test_distribution_return_compares_each_dividend_with_the_capital_then() -> None:
    def pay(day: date, amount: int, kind: FlowKind) -> FlowDraft:
        return FlowDraft(day, amount, kind, FlowPrecision.EXACT)

    flows = [
        pay(date(2026, 1, 1), 120_000, FlowKind.PAYMENT),
        pay(date(2026, 2, 1), 600, FlowKind.DIVIDEND),
        pay(date(2026, 2, 5), 30_000, FlowKind.PAYMENT),
        pay(date(2026, 3, 1), 600, FlowKind.DIVIDEND),
    ]

    rate, method = distribution_return(flows)

    # (600 / 120_000 + 600 / 150_000) / 2 * 12
    assert (rate, method) == (Decimal("5.4"), ReturnMethod.DISTRIBUTION)


def test_distribution_return_is_unknown_without_dividend() -> None:
    assert distribution_return([_payment(FlowPrecision.EXACT)]) == (
        None,
        ReturnMethod.UNKNOWN,
    )


def test_savings_rate_is_averaged_over_the_days() -> None:
    rates = [
        ReferenceSavingsRate(
            product="Livret A",
            effective_from=date(2026, 1, 1),
            rate_percent=Decimal(1),
            source="s",
        ),
        ReferenceSavingsRate(
            product="Livret A",
            effective_from=date(2026, 1, 3),
            rate_percent=Decimal(3),
            source="s",
        ),
    ]

    assert savings_rate_return(rates, date(2026, 1, 1), date(2026, 1, 5)) == Decimal(2)
    assert savings_rate_return(rates, date(2026, 1, 9), date(2026, 1, 9)) == Decimal(3)

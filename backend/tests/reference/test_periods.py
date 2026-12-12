from datetime import date

import pytest

from money_tracker_backend.models import ReferenceSavingsRate
from money_tracker_backend.reference.periods import check_periods, in_effect


def _rate(start: date, end: date | None = None) -> ReferenceSavingsRate:
    return ReferenceSavingsRate(
        product="Livret A",
        effective_from=start,
        effective_to=end,
        rate_percent=1,
        source="s",
    )


def test_open_period_holds_until_the_next_one() -> None:
    first, second = _rate(date(2026, 2, 1)), _rate(date(2026, 8, 1))

    assert in_effect([first, second], date(2026, 7, 31)) is first
    assert in_effect([first, second], date(2026, 8, 1)) is second
    assert in_effect([first, second], date(2026, 1, 31)) is None


def test_end_date_is_included_then_nothing_is_in_effect() -> None:
    rate = _rate(date(2026, 2, 1), date(2026, 3, 31))

    assert in_effect([rate], date(2026, 3, 31)) is rate
    assert in_effect([rate], date(2026, 4, 1)) is None


def test_overlapping_periods_are_refused() -> None:
    with pytest.raises(ValueError, match="overlap"):
        check_periods(
            [_rate(date(2026, 2, 1), date(2026, 8, 1)), _rate(date(2026, 8, 1))],
            lambda row: row.product,
            "rates",
        )


def test_same_start_twice_is_refused() -> None:
    with pytest.raises(ValueError, match="overlap"):
        check_periods(
            [_rate(date(2026, 2, 1)), _rate(date(2026, 2, 1))],
            lambda row: row.product,
            "rates",
        )


def test_reversed_period_is_refused() -> None:
    with pytest.raises(ValueError, match="ends before"):
        check_periods(
            [_rate(date(2026, 2, 1), date(2026, 1, 1))],
            lambda row: row.product,
            "rates",
        )

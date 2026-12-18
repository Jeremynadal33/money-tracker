from datetime import date

import pytest

from money_tracker_backend.models import ContractOwnership
from money_tracker_backend.reference.ownership import check_shares


def _share(
    owner_id: int, percent: int, start: date, end: date | None = None
) -> ContractOwnership:
    return ContractOwnership(
        contract_key="abeille:A1",
        owner_id=owner_id,
        share_percent=percent,
        effective_from=start,
        effective_to=end,
    )


def test_shares_totalling_100_are_accepted() -> None:
    check_shares([_share(1, 60, date(2024, 1, 1)), _share(2, 40, date(2024, 1, 1))])


def test_contract_without_rows_needs_no_check() -> None:
    check_shares([])


def test_shares_below_100_are_refused() -> None:
    with pytest.raises(ValueError, match="90"):
        check_shares([_share(1, 50, date(2024, 1, 1)), _share(2, 40, date(2024, 1, 1))])


def test_shares_above_100_are_refused() -> None:
    with pytest.raises(ValueError, match="110"):
        check_shares([_share(1, 60, date(2024, 1, 1)), _share(2, 50, date(2024, 1, 1))])


def test_a_later_period_is_checked_too() -> None:
    rows = [
        _share(1, 100, date(2024, 1, 1), date(2024, 12, 31)),
        _share(1, 50, date(2025, 1, 1)),
    ]

    with pytest.raises(ValueError, match="2025-01-01"):
        check_shares(rows)


def test_a_gap_between_periods_is_refused() -> None:
    rows = [
        _share(1, 100, date(2024, 1, 1), date(2024, 6, 30)),
        _share(1, 100, date(2025, 1, 1)),
    ]

    with pytest.raises(ValueError, match="2024-07-01"):
        check_shares(rows)


def test_a_new_period_replaces_every_owner_of_the_previous_one() -> None:
    rows = [
        _share(1, 50, date(2024, 1, 1)),
        _share(2, 50, date(2024, 1, 1)),
        _share(1, 100, date(2026, 11, 1)),
    ]

    check_shares(rows)


def test_owner_replacing_another_keeps_the_total() -> None:
    rows = [
        _share(1, 100, date(2024, 1, 1), date(2024, 12, 31)),
        _share(2, 100, date(2025, 1, 1)),
    ]

    check_shares(rows)


def test_a_closed_contract_is_accepted() -> None:
    check_shares([_share(1, 100, date(2024, 1, 1), date(2024, 12, 31))])

"""Validity periods of reference rows: see DatedPeriod."""

from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable
from datetime import date
from itertools import pairwise

from money_tracker_backend.models.reference import DatedPeriod


def check_periods[T: DatedPeriod](
    rows: Iterable[T], key: Callable[[T], Hashable], label: str
) -> None:
    """Refuse reversed periods and periods of the same key that overlap."""
    by_key: dict[Hashable, list[T]] = defaultdict(list)
    for row in rows:
        if row.effective_to is not None and row.effective_to < row.effective_from:
            raise ValueError(f"{label}: {key(row)} ends before it starts")
        by_key[key(row)].append(row)
    for row_key, periods in by_key.items():
        periods.sort(key=lambda row: row.effective_from)
        for current, following in pairwise(periods):
            if current.effective_from == following.effective_from or (
                current.effective_to is not None
                and current.effective_to >= following.effective_from
            ):
                raise ValueError(
                    f"{label}: periods of {row_key} overlap on "
                    f"{following.effective_from.isoformat()}"
                )


def in_effect[T: DatedPeriod](rows: Iterable[T], on: date) -> T | None:
    """Row in effect on a date, among the rows of a single key."""
    started = sorted(
        (row for row in rows if row.effective_from <= on),
        key=lambda row: row.effective_from,
    )
    if not started:
        return None
    latest = started[-1]
    if latest.effective_to is not None and latest.effective_to < on:
        return None
    return latest

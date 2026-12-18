"""Shares of a contract: whoever holds it, the owners always make up 100 %."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal

from money_tracker_backend.models import ContractOwnership

TOTAL = Decimal(100)


def check_shares(rows: Iterable[ContractOwnership]) -> None:
    """Refuse a contract whose shares do not total 100 % on some day.

    Shares only change where a period starts or ends, so checking those days
    covers every day from the first period on. A contract without any row is
    held 100 % by the default owner and needs no check, and a contract whose
    last period has ended is simply closed.
    """
    by_contract: dict[str, list[ContractOwnership]] = defaultdict(list)
    for row in rows:
        by_contract[row.contract_key].append(row)
    for contract_key, contract_rows in by_contract.items():
        last_start = max(row.effective_from for row in contract_rows)
        for day in _change_days(contract_rows):
            total = _total_on(contract_rows, day)
            closed = total == 0 and day > last_start
            if total != TOTAL and not closed:
                raise ValueError(
                    f"{contract_key}: les quotes-parts totalisent {total:f} % "
                    f"au {day.isoformat()}, il en faut 100 %"
                )


def _change_days(rows: list[ContractOwnership]) -> set[date]:
    days = {row.effective_from for row in rows}
    days |= {row.effective_to + timedelta(days=1) for row in rows if row.effective_to}
    return days


def shares_in_effect(
    rows: Iterable[ContractOwnership], day: date
) -> list[ContractOwnership]:
    """Owners of a contract on a day: the period started last replaces the others."""
    started = [row for row in rows if row.effective_from <= day]
    if not started:
        return []
    latest = max(row.effective_from for row in started)
    return [
        row
        for row in started
        if row.effective_from == latest
        and (row.effective_to is None or row.effective_to >= day)
    ]


def _total_on(rows: list[ContractOwnership], day: date) -> Decimal:
    return sum((row.share_percent for row in shares_in_effect(rows, day)), Decimal(0))

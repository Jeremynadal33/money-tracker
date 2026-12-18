"""Shares of a contract: whoever holds it, the owners always make up 100 %."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from decimal import Decimal

from money_tracker_backend.models import ContractOwnership
from money_tracker_backend.reference.periods import in_effect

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


def _total_on(rows: list[ContractOwnership], day: date) -> Decimal:
    by_owner: dict[int, list[ContractOwnership]] = defaultdict(list)
    for row in rows:
        by_owner[row.owner_id].append(row)
    total = Decimal(0)
    for owner_rows in by_owner.values():
        row = in_effect(owner_rows, day)
        if row:
            total += row.share_percent
    return total

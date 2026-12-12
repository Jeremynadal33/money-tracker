from datetime import date

from money_tracker_backend.gold.daily import daily_values
from money_tracker_backend.models import GoldContractSnapshot


def _snapshot(day: date, value: int) -> GoldContractSnapshot:
    return GoldContractSnapshot(
        contract_key="c",
        valued_on=day,
        value_cents=value,
        purchase_value_cents=value,
        invested_cents=None,
    )


def test_last_snapshot_is_carried_forward_until_today() -> None:
    values = daily_values(
        [_snapshot(date(2026, 1, 3), 30), _snapshot(date(2026, 1, 1), 10)],
        until=date(2026, 1, 4),
    )

    assert [(v.day.day, v.value_cents) for v in values] == [
        (1, 10),
        (2, 10),
        (3, 30),
        (4, 30),
    ]

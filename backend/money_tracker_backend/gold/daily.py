from datetime import date, timedelta

from money_tracker_backend.models import GoldContractSnapshot, GoldDailyValue


def daily_values(
    snapshots: list[GoldContractSnapshot], until: date
) -> list[GoldDailyValue]:
    """One value a day from the first snapshot, the last one carried forward."""
    ordered = sorted(snapshots, key=lambda snapshot: snapshot.valued_on)
    values = []
    for current, following in zip(ordered, [*ordered[1:], None], strict=True):
        end = following.valued_on if following else until + timedelta(days=1)
        day = current.valued_on
        while day < end:
            values.append(
                GoldDailyValue(
                    contract_key=current.contract_key,
                    day=day,
                    value_cents=current.value_cents,
                    purchase_value_cents=current.purchase_value_cents,
                    invested_cents=current.invested_cents,
                )
            )
            day += timedelta(days=1)
    return values

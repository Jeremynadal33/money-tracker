from datetime import date

from sqlmodel import Session, func, select

from money_tracker_backend.models import GoldContract
from money_tracker_backend.pipeline.sources import SOURCES, SourceSpec


def latest_valuations(session: Session) -> dict[str, date]:
    return dict(
        session.exec(
            select(GoldContract.source, func.max(GoldContract.valued_on)).group_by(
                GoldContract.source
            )
        ).all()
    )


def age(
    spec: SourceSpec, valued_on: date | None, today: date
) -> tuple[int | None, bool]:
    if valued_on is None:
        return None, True
    days = (today - valued_on).days
    return days, days > spec.max_age_days


__all__ = ["SOURCES", "age", "latest_valuations"]

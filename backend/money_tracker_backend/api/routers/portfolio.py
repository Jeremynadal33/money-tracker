from datetime import date
from decimal import Decimal

from fastapi import APIRouter

from money_tracker_backend import portfolio
from money_tracker_backend.api.dependencies import Authenticated, SessionDep
from money_tracker_backend.api.query import (
    ContributionGroup,
    HistoryGroup,
    OwnerQuery,
    Period,
    ValuationQuery,
)
from money_tracker_backend.api.schemas import (
    ContributionOut,
    FreshnessOut,
    GroupOut,
    HistoryPointOut,
    SummaryOut,
)
from money_tracker_backend.freshness import SOURCES, age, latest_valuations

router = APIRouter(
    prefix="/portfolio", tags=["portfolio"], dependencies=[Authenticated]
)


def _groups(groups: list[portfolio.Group], total_cents: int) -> list[GroupOut]:
    return [
        GroupOut(
            key=group.key,
            value_cents=group.value_cents,
            share_percent=(
                (Decimal(group.value_cents) * 100 / total_cents).quantize(
                    Decimal("0.1")
                )
                if total_cents
                else Decimal(0)
            ),
            rate_percent=group.rate_percent,
            coverage_percent=group.coverage_percent,
        )
        for group in groups
    ]


@router.get("/summary")
def summary(
    session: SessionDep,
    owner: OwnerQuery = portfolio.HOUSEHOLD,
    valuation: ValuationQuery = portfolio.Valuation.WITHDRAWAL,
) -> SummaryOut:
    views = portfolio.contract_views(session, owner, valuation)
    total = portfolio.total(views)
    known = [view for view in views if view.invested_cents is not None]
    valuations = latest_valuations(session)
    today = date.today()
    freshness = []
    for spec in SOURCES.values():
        age_days, stale = age(spec, valuations.get(spec.name), today)
        freshness.append(
            FreshnessOut(
                source=spec.name,
                label=spec.label,
                valued_on=valuations.get(spec.name),
                age_days=age_days,
                max_age_days=spec.max_age_days,
                stale=stale,
            )
        )
    return SummaryOut(
        valued_on=max((view.contract.valued_on for view in views), default=None),
        total_cents=total.value_cents,
        invested_cents=sum(view.invested_cents for view in known),
        gain_cents=sum(view.value_cents - view.invested_cents for view in known),
        rate_percent=total.rate_percent,
        coverage_percent=total.coverage_percent,
        by_asset_class=_groups(
            portfolio.breakdown(views, "asset_class", valuation), total.value_cents
        ),
        by_provider=_groups(
            portfolio.breakdown(views, "provider", valuation), total.value_cents
        ),
        by_envelope=_groups(
            portfolio.breakdown(views, "envelope", valuation), total.value_cents
        ),
        freshness=freshness,
    )


@router.get("/history")
def history(
    session: SessionDep,
    owner: OwnerQuery = portfolio.HOUSEHOLD,
    valuation: ValuationQuery = portfolio.Valuation.WITHDRAWAL,
    group_by: HistoryGroup = None,
) -> list[HistoryPointOut]:
    return [
        HistoryPointOut(**point)
        for point in portfolio.history(session, owner, valuation, group_by)
    ]


@router.get("/contributions")
def contributions(
    session: SessionDep,
    owner: OwnerQuery = portfolio.HOUSEHOLD,
    period: Period = "month",
    group_by: ContributionGroup = "provider",
) -> list[ContributionOut]:
    return [
        ContributionOut(**bucket)
        for bucket in portfolio.contributions(session, owner, period, group_by)
    ]

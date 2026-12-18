from datetime import date
from decimal import Decimal

from fastapi import APIRouter, HTTPException, status

from money_tracker_backend import loans as loan_math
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
    AppliedPrepaymentOut,
    ContributionOut,
    FreshnessOut,
    GroupOut,
    HistoryPointOut,
    InstallmentOut,
    LoanOut,
    NextInstallmentOut,
    SimulationIn,
    SimulationOut,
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
    liabilities = portfolio.liabilities(portfolio.loan_views(session, owner, today))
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
        liabilities_cents=liabilities,
        net_cents=total.value_cents - liabilities,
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


def _loan_out(view: portfolio.LoanView) -> LoanOut:
    loan, schedule = view.loan, view.schedule
    nxt = view.next_installment
    return LoanOut(
        key=loan.loan_key,
        label=loan.label,
        lender=loan.lender,
        funded_on=loan.effective_from,
        end_on=schedule.end_on,
        principal_cents=portfolio.scaled(loan.principal_cents, view.share),
        annual_rate_percent=loan.annual_rate_percent,
        term_months=loan.term_months,
        monthly_payment_cents=portfolio.scaled(loan.monthly_payment_cents, view.share),
        insurance_monthly_cents=portfolio.scaled(
            loan.insurance_monthly_cents, view.share
        ),
        share_percent=view.share * 100,
        outstanding_cents=view.outstanding_cents,
        repaid_percent=(
            (
                Decimal(loan.principal_cents - schedule.balance_on(date.today()))
                * 100
                / loan.principal_cents
            ).quantize(Decimal("0.1"))
        ),
        remaining_interest_cents=view.remaining_interest_cents,
        total_interest_cents=portfolio.scaled(
            schedule.total_interest_cents, view.share
        ),
        payments_made=schedule.paid_count(date.today()),
        next_installment=(
            None
            if nxt is None
            else NextInstallmentOut(
                number=nxt.number,
                due_on=nxt.due_on,
                payment_cents=portfolio.scaled(nxt.payment_cents, view.share),
                insurance_cents=portfolio.scaled(nxt.insurance_cents, view.share),
            )
        ),
    )


@router.get("/loans")
def loans(
    session: SessionDep, owner: OwnerQuery = portfolio.HOUSEHOLD
) -> list[LoanOut]:
    return [
        _loan_out(view) for view in portfolio.loan_views(session, owner, date.today())
    ]


@router.get("/loans/{key}/schedule")
def loan_schedule(
    key: str, session: SessionDep, owner: OwnerQuery = portfolio.HOUSEHOLD
) -> list[InstallmentOut]:
    for view in portfolio.loan_views(session, owner, date.today()):
        if view.loan.loan_key == key:
            return [
                InstallmentOut(
                    number=item.number,
                    due_on=item.due_on,
                    payment_cents=portfolio.scaled(item.payment_cents, view.share),
                    interest_cents=portfolio.scaled(item.interest_cents, view.share),
                    principal_cents=portfolio.scaled(item.principal_cents, view.share),
                    insurance_cents=portfolio.scaled(item.insurance_cents, view.share),
                    balance_cents=portfolio.scaled(item.balance_cents, view.share),
                )
                for item in view.schedule.installments
            ]
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")


@router.post("/loans/{key}/simulation")
def loan_simulation(key: str, body: SimulationIn, session: SessionDep) -> SimulationOut:
    """Replays a loan with partial repayments, whatever the owner's share."""
    for view in portfolio.loan_views(session, portfolio.HOUSEHOLD, date.today()):
        if view.loan.loan_key != key:
            continue
        try:
            result = loan_math.simulate(
                view.schedule,
                [
                    loan_math.PrepaymentRequest(p.on, p.amount_cents, p.mode)
                    for p in body.prepayments
                ],
            )
        except ValueError as error:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
            ) from error
        return SimulationOut(
            applied=[
                AppliedPrepaymentOut(
                    on=item.request.on,
                    amount_cents=item.request.amount_cents,
                    mode=item.request.mode,
                    balance_before_cents=item.balance_before_cents,
                    balance_after_cents=item.balance_after_cents,
                    monthly_payment_cents=item.monthly_payment_cents,
                    remaining_months=item.remaining_months,
                    penalty_cents=item.penalty_cents,
                )
                for item in result.applied
            ],
            original_end_on=view.schedule.end_on,
            new_end_on=result.end_on,
            months_saved=result.months_saved,
            interest_saved_cents=result.interest_saved_cents,
            penalty_cents=result.penalty_cents,
            net_saving_cents=result.net_saving_cents,
        )
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")

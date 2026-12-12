from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from money_tracker_backend import portfolio
from money_tracker_backend.api.dependencies import Authenticated, SessionDep
from money_tracker_backend.api.query import OwnerQuery, ValuationQuery
from money_tracker_backend.api.schemas import (
    ContractDetailOut,
    ContractOut,
    FlowOut,
    HoldingOut,
    SnapshotOut,
)
from money_tracker_backend.models import (
    GoldCashFlow,
    GoldContractSnapshot,
    Valuation,
)

router = APIRouter(
    prefix="/contracts", tags=["contracts"], dependencies=[Authenticated]
)


def _contract_out(view: portfolio.ContractView) -> dict:
    contract = view.contract
    return {
        **contract.model_dump(),
        "share_percent": view.share * 100,
        "value_cents": view.value_cents,
        "invested_cents": view.invested_cents,
        "gain_cents": (
            None
            if view.invested_cents is None
            else view.value_cents - view.invested_cents
        ),
        "rate_percent": view.rate_percent,
        "method": view.method,
    }


@router.get("")
def list_contracts(
    session: SessionDep,
    owner: OwnerQuery = portfolio.HOUSEHOLD,
    valuation: ValuationQuery = Valuation.WITHDRAWAL,
) -> list[ContractOut]:
    views = portfolio.contract_views(session, owner, valuation)
    return [ContractOut(**_contract_out(view)) for view in views]


@router.get("/{key}")
def get_contract(
    key: str,
    session: SessionDep,
    owner: OwnerQuery = portfolio.HOUSEHOLD,
    valuation: ValuationQuery = Valuation.WITHDRAWAL,
) -> ContractDetailOut:
    views = {
        view.contract.key: view
        for view in portfolio.contract_views(session, owner, valuation)
    }
    view = views.get(key)
    if view is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    holdings = []
    for holding in sorted(
        view.holdings, key=lambda h: portfolio.holding_value(h, valuation), reverse=True
    ):
        value = portfolio.scaled(
            portfolio.holding_value(holding, valuation), view.share
        )
        invested = (
            None
            if holding.invested_cents is None
            else portfolio.scaled(holding.invested_cents, view.share)
        )
        holdings.append(
            HoldingOut(
                support=holding.support,
                asset_class=holding.asset_class,
                value_cents=value,
                invested_cents=invested,
                gain_cents=None if invested is None else value - invested,
            )
        )
    flows = session.exec(
        select(GoldCashFlow)
        .where(GoldCashFlow.contract_key == key)
        .order_by(GoldCashFlow.flow_date.desc())
    ).all()
    snapshots = session.exec(
        select(GoldContractSnapshot)
        .where(GoldContractSnapshot.contract_key == key)
        .order_by(GoldContractSnapshot.valued_on)
    ).all()
    return ContractDetailOut(
        **_contract_out(view),
        holdings=holdings,
        flows=[
            FlowOut(
                **flow.model_dump(exclude={"amount_cents"}),
                amount_cents=portfolio.scaled(flow.amount_cents, view.share),
            )
            for flow in flows
        ],
        snapshots=[
            SnapshotOut(
                valued_on=s.valued_on,
                value_cents=portfolio.scaled(
                    s.purchase_value_cents
                    if valuation == Valuation.PURCHASE
                    else s.value_cents,
                    view.share,
                ),
                invested_cents=(
                    None
                    if s.invested_cents is None
                    else portfolio.scaled(s.invested_cents, view.share)
                ),
            )
            for s in snapshots
        ],
    )

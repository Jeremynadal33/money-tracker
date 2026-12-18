"""Edition of the shares of a contract, one period at a time with all its owners."""

from collections import defaultdict

from fastapi import APIRouter, HTTPException, status
from sqlmodel import Session, select

from money_tracker_backend.api.dependencies import (
    Authenticated,
    OriginCheck,
    SessionDep,
)
from money_tracker_backend.api.schemas import OwnershipIn, OwnershipOut, ShareIn
from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.models import ContractOwnership, Owner
from money_tracker_backend.reference.csv_tables import OWNERSHIPS
from money_tracker_backend.reference.ownership import check_shares
from money_tracker_backend.reference.periods import check_periods

router = APIRouter(
    prefix="/admin/ownerships", tags=["references"], dependencies=[Authenticated]
)


def _period(row: ContractOwnership) -> tuple:
    return (row.contract_key, row.effective_from, row.effective_to)


def _grouped(rows: list[ContractOwnership]) -> list[list[ContractOwnership]]:
    groups = defaultdict(list)
    for row in sorted(rows, key=lambda row: row.id):
        groups[_period(row)].append(row)
    return list(groups.values())


def _out(group: list[ContractOwnership]) -> OwnershipOut:
    first = group[0]
    return OwnershipOut(
        id=first.id,
        contract_key=first.contract_key,
        effective_from=first.effective_from,
        effective_to=first.effective_to,
        shares=[
            ShareIn(owner_id=r.owner_id, share_percent=r.share_percent) for r in group
        ],
    )


def _group_of(session: Session, row_id: int) -> list[ContractOwnership]:
    row = session.get(ContractOwnership, row_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    return [
        other
        for other in session.exec(
            select(ContractOwnership).where(
                ContractOwnership.contract_key == row.contract_key
            )
        )
        if _period(other) == _period(row)
    ]


def _check(
    session: Session,
    kept: list[ContractOwnership],
    candidates: list[ContractOwnership],
) -> None:
    owner_ids = {owner.id for owner in session.exec(select(Owner))}
    if unknown := {c.owner_id for c in candidates} - owner_ids:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"Titulaire inconnu : {unknown}"
        )
    rows = [*kept, *candidates]
    try:
        check_periods(rows, OWNERSHIPS.key, OWNERSHIPS.name)
        check_shares(rows)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


def _contract_rows(session: Session, contract_key: str) -> list[ContractOwnership]:
    return list(
        session.exec(
            select(ContractOwnership).where(
                ContractOwnership.contract_key == contract_key
            )
        )
    )


def _candidates(body: OwnershipIn) -> list[ContractOwnership]:
    owners = [share.owner_id for share in body.shares]
    if len(set(owners)) != len(owners):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Un titulaire ne peut apparaître qu'une fois",
        )
    return [
        ContractOwnership(
            contract_key=body.contract_key,
            owner_id=share.owner_id,
            share_percent=share.share_percent,
            effective_from=body.effective_from,
            effective_to=body.effective_to,
        )
        for share in body.shares
    ]


def _replace(
    session: Session, replaced: list[ContractOwnership], body: OwnershipIn
) -> list[ContractOwnership]:
    candidates = _candidates(body)
    contract_rows = _contract_rows(session, body.contract_key)
    replaced_ids = {row.id for row in replaced}
    kept = [row for row in contract_rows if row.id not in replaced_ids]
    _check(session, kept, candidates)
    for row in replaced:
        session.delete(row)
    session.flush()
    session.add_all(candidates)
    session.commit()
    rebuild_gold(session)
    return _grouped(_contract_rows(session, body.contract_key))


@router.get("")
def list_ownerships(session: SessionDep) -> list[OwnershipOut]:
    groups = _grouped(list(session.exec(select(ContractOwnership))))
    groups.sort(key=lambda g: (g[0].contract_key, g[0].effective_from))
    return [_out(group) for group in groups]


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[OriginCheck])
def create_ownership(body: OwnershipIn, session: SessionDep) -> OwnershipOut:
    groups = _replace(session, [], body)
    return _out(_find(groups, body))


@router.put("/{row_id}", dependencies=[OriginCheck])
def update_ownership(
    row_id: int, body: OwnershipIn, session: SessionDep
) -> OwnershipOut:
    replaced = _group_of(session, row_id)
    if replaced[0].contract_key != body.contract_key:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Le contrat d'une quote-part ne change pas",
        )
    groups = _replace(session, replaced, body)
    return _out(_find(groups, body))


@router.delete(
    "/{row_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[OriginCheck]
)
def delete_ownership(row_id: int, session: SessionDep) -> None:
    group = _group_of(session, row_id)
    contract_key = group[0].contract_key
    ids = {row.id for row in group}
    kept = [r for r in _contract_rows(session, contract_key) if r.id not in ids]
    _check(session, kept, [])
    for row in group:
        session.delete(row)
    session.commit()
    rebuild_gold(session)


def _find(groups: list[list[ContractOwnership]], body: OwnershipIn):
    wanted = (body.contract_key, body.effective_from, body.effective_to)
    return next(group for group in groups if _period(group[0]) == wanted)

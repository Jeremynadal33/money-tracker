"""Edition of the dated reference tables; every change rebuilds gold."""

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ValidationError
from sqlmodel import Session, select

from money_tracker_backend.api.dependencies import (
    Authenticated,
    OriginCheck,
    SessionDep,
)
from money_tracker_backend.api.schemas import OwnerIn, OwnerOut
from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.models import (
    Owner,
    ReferenceScheduledAllocation,
)
from money_tracker_backend.reference.csv_tables import ALL_TABLES, OWNERSHIPS, CsvTable
from money_tracker_backend.reference.periods import check_periods

router = APIRouter(prefix="/admin", tags=["references"], dependencies=[Authenticated])

SCHEDULED = "scheduled_payments"


class AllocationIn(BaseModel):
    support: str
    percent: Decimal


def _table(name: str) -> CsvTable:
    table = ALL_TABLES.get(name)
    if table is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    return table


def _editable_table(name: str) -> CsvTable:
    """Ownership rows only change by contract, see the ownerships router."""
    if name == OWNERSHIPS.name:
        raise HTTPException(
            status.HTTP_405_METHOD_NOT_ALLOWED, "Utiliser /admin/ownerships"
        )
    return _table(name)


def _allocations(session: Session, payment_id: int) -> list[dict]:
    return [
        {"support": a.support, "percent": a.percent}
        for a in session.exec(
            select(ReferenceScheduledAllocation).where(
                ReferenceScheduledAllocation.payment_id == payment_id
            )
        )
    ]


def _out(session: Session, name: str, row) -> dict[str, Any]:
    data = row.model_dump(exclude={"ingested_at"})
    if name == SCHEDULED:
        data["allocations"] = _allocations(session, row.id)
    return data


def _validate(table: CsvTable, data: dict[str, Any]):
    try:
        return table.model.model_validate(data)
    except ValidationError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, error.errors(include_url=False)
        ) from error


def _check(session: Session, table: CsvTable, candidate, replaced_id: int | None):
    rows = [
        row
        for row in session.exec(select(table.model))
        if row.id not in (replaced_id, candidate.id)
    ]
    try:
        check_periods([*rows, candidate], table.key, table.name)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


def _save_allocations(
    session: Session, payment_id: int, allocations: list[dict] | None
) -> None:
    if allocations is None:
        return
    parsed = [AllocationIn.model_validate(a) for a in allocations]
    if parsed and sum(a.percent for a in parsed) != 100:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "La répartition doit totaliser 100 %",
        )
    for existing in session.exec(
        select(ReferenceScheduledAllocation).where(
            ReferenceScheduledAllocation.payment_id == payment_id
        )
    ):
        session.delete(existing)
    session.add_all(
        ReferenceScheduledAllocation(
            payment_id=payment_id, support=a.support, percent=a.percent
        )
        for a in parsed
    )


@router.get("/references/{name}")
def list_rows(name: str, session: SessionDep) -> list[dict[str, Any]]:
    table = _table(name)
    rows = session.exec(
        select(table.model).order_by(table.model.effective_from.desc())
    ).all()
    return [_out(session, name, row) for row in rows]


@router.post(
    "/references/{name}",
    status_code=status.HTTP_201_CREATED,
    dependencies=[OriginCheck],
)
def create_row(name: str, body: dict[str, Any], session: SessionDep) -> dict[str, Any]:
    table = _editable_table(name)
    allocations = body.pop("allocations", None)
    body.pop("id", None)
    row = _validate(table, body)
    _check(session, table, row, None)
    session.add(row)
    session.flush()
    if name == SCHEDULED:
        _save_allocations(session, row.id, allocations)
    session.commit()
    rebuild_gold(session)
    return _out(session, name, session.get(table.model, row.id))


@router.put("/references/{name}/{row_id}", dependencies=[OriginCheck])
def update_row(
    name: str, row_id: int, body: dict[str, Any], session: SessionDep
) -> dict[str, Any]:
    table = _editable_table(name)
    row = session.get(table.model, row_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    allocations = body.pop("allocations", None)
    candidate = _validate(table, {**row.model_dump(), **body, "id": row_id})
    _check(session, table, candidate, row_id)
    for field, value in candidate.model_dump(exclude={"id"}).items():
        setattr(row, field, value)
    session.add(row)
    if name == SCHEDULED:
        _save_allocations(session, row_id, allocations)
    session.commit()
    rebuild_gold(session)
    return _out(session, name, session.get(table.model, row_id))


@router.delete(
    "/references/{name}/{row_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[OriginCheck],
)
def delete_row(name: str, row_id: int, session: SessionDep) -> None:
    table = _editable_table(name)
    row = session.get(table.model, row_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    if name == SCHEDULED:
        _save_allocations(session, row_id, [])
    session.delete(row)
    session.commit()
    rebuild_gold(session)


@router.get("/references/{name}/export")
def export_rows(name: str, session: SessionDep) -> Response:
    table = _table(name)
    return Response(
        table.export(session),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{table.filename}"'},
    )


@router.get("/owners")
def list_owners(session: SessionDep) -> list[OwnerOut]:
    return [
        OwnerOut.model_validate(owner, from_attributes=True)
        for owner in session.exec(select(Owner).order_by(Owner.id))
    ]


@router.post("/owners", status_code=status.HTTP_201_CREATED, dependencies=[OriginCheck])
def create_owner(body: OwnerIn, session: SessionDep) -> OwnerOut:
    if session.exec(select(Owner).where(Owner.name == body.name)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Ce titulaire existe déjà")
    owner = Owner(name=body.name)
    session.add(owner)
    session.commit()
    session.refresh(owner)
    return OwnerOut.model_validate(owner, from_attributes=True)

from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile, status
from sqlmodel import func, select

from money_tracker_backend.api.dependencies import (
    Authenticated,
    OriginCheck,
    SessionDep,
)
from money_tracker_backend.api.schemas import (
    IssueOut,
    PasteIn,
    RunOut,
    SourceOut,
    SupportOut,
)
from money_tracker_backend.freshness import SOURCES, age, latest_valuations
from money_tracker_backend.models import (
    BronzeDocument,
    GoldContract,
    GoldHolding,
    GoldIssue,
    IngestionRun,
    RunTrigger,
)
from money_tracker_backend.pipeline.run import (
    InvalidUploadError,
    Runner,
    SourceBusyError,
    Upload,
    abeille_upload,
    credit_agricole_upload,
)
from money_tracker_backend.pipeline.sources import UpdateMode

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Authenticated])


def _runner(request: Request) -> Runner:
    return request.app.state.runner


def _submit(
    request: Request, source: str, trigger: RunTrigger, upload: Upload | None = None
) -> RunOut:
    try:
        run = _runner(request).submit(source, trigger, upload)
    except SourceBusyError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    return RunOut.model_validate(run, from_attributes=True)


def _spec(name: str, mode: UpdateMode):
    spec = SOURCES.get(name)
    if spec is None or spec.mode != mode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    return spec


@router.get("/sources")
def list_sources(session: SessionDep) -> list[SourceOut]:
    valuations = latest_valuations(session)
    landed = dict(
        session.exec(
            select(BronzeDocument.source, func.max(BronzeDocument.landed_at)).group_by(
                BronzeDocument.source
            )
        ).all()
    )
    today = date.today()
    sources = []
    for spec in SOURCES.values():
        last_run = session.exec(
            select(IngestionRun)
            .where(IngestionRun.source == spec.name)
            .order_by(IngestionRun.started_at.desc())
        ).first()
        age_days, stale = age(spec, valuations.get(spec.name), today)
        sources.append(
            SourceOut(
                name=spec.name,
                label=spec.label,
                mode=spec.mode,
                procedure=spec.procedure,
                max_age_days=spec.max_age_days,
                valued_on=valuations.get(spec.name),
                age_days=age_days,
                stale=stale,
                last_landed_at=landed.get(spec.name),
                last_run=(
                    RunOut.model_validate(last_run, from_attributes=True)
                    if last_run
                    else None
                ),
            )
        )
    return sources


@router.get("/runs")
def list_runs(session: SessionDep, limit: int = 20) -> list[RunOut]:
    runs = session.exec(
        select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(limit)
    ).all()
    return [RunOut.model_validate(run, from_attributes=True) for run in runs]


@router.post(
    "/sources/{name}/refresh",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[OriginCheck],
)
def refresh(name: str, request: Request) -> RunOut:
    _spec(name, UpdateMode.FETCH)
    return _submit(request, name, RunTrigger.MANUAL)


@router.post(
    "/sources/{name}/upload",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[OriginCheck],
)
async def upload(
    name: str, request: Request, file: Annotated[UploadFile, File()]
) -> RunOut:
    _spec(name, UpdateMode.UPLOAD)
    try:
        document = abeille_upload(file.filename or "", await file.read())
    except InvalidUploadError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error
    return _submit(request, name, RunTrigger.UPLOAD, document)


@router.post(
    "/sources/{name}/paste",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[OriginCheck],
)
def paste(name: str, body: PasteIn, request: Request) -> RunOut:
    _spec(name, UpdateMode.PASTE)
    try:
        document = credit_agricole_upload(body.text)
    except InvalidUploadError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
        ) from error
    return _submit(request, name, RunTrigger.UPLOAD, document)


@router.get("/issues")
def list_issues(session: SessionDep) -> list[IssueOut]:
    return [
        IssueOut.model_validate(issue, from_attributes=True)
        for issue in session.exec(select(GoldIssue))
    ]


@router.get("/supports")
def list_supports(session: SessionDep) -> list[SupportOut]:
    """Supports held today, the unclassified ones first."""
    latest = {c.key: c.valued_on for c in session.exec(select(GoldContract))}
    supports: dict[str, SupportOut] = {}
    for holding in session.exec(select(GoldHolding)):
        if holding.valued_on != latest.get(holding.contract_key):
            continue
        current = supports.get(holding.support)
        if current is None:
            supports[holding.support] = SupportOut(
                support=holding.support,
                asset_class=holding.asset_class,
                value_cents=holding.value_cents,
            )
        else:
            current.value_cents += holding.value_cents
    return sorted(
        supports.values(),
        key=lambda s: (s.asset_class != "unclassified", -s.value_cents),
    )

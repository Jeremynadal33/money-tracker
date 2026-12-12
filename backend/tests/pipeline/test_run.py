from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import init_db
from money_tracker_backend.models import (
    GoldContract,
    IngestionRun,
    RunStatus,
    RunTrigger,
)
from money_tracker_backend.pipeline import run as pipeline
from money_tracker_backend.pipeline.run import (
    InvalidUploadError,
    Runner,
    SourceBusyError,
    abeille_upload,
    credit_agricole_upload,
    update_source,
)
from tests.sources.credit_agricole.fixtures import SYNTHESIS_JSON

NOW = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)


@pytest.fixture
def engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Engine:
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    init_db(engine)
    return engine


def test_pasted_synthesis_goes_from_bronze_to_gold(
    session: Session, tmp_path: Path
) -> None:
    summary = update_source(
        session,
        "credit_agricole",
        credit_agricole_upload(SYNTHESIS_JSON),
        NOW,
        tmp_path / "bronze",
        tmp_path / "inbox",
    )

    assert summary.startswith("1 nouveau(x) document(s), 1 chargé(s)")
    assert session.exec(select(GoldContract)).first() is not None


def test_the_same_paste_twice_lands_nothing(session: Session, tmp_path: Path) -> None:
    upload = credit_agricole_upload(SYNTHESIS_JSON)
    update_source(session, "credit_agricole", upload, NOW, tmp_path, tmp_path / "in")

    summary = update_source(
        session, "credit_agricole", upload, NOW, tmp_path, tmp_path / "in"
    )

    assert summary.startswith("0 nouveau(x)")


def test_invalid_json_is_refused() -> None:
    with pytest.raises(InvalidUploadError, match="JSON"):
        credit_agricole_upload("<html>")


def test_abeille_upload_must_be_a_pdf() -> None:
    with pytest.raises(InvalidUploadError, match="PDF"):
        abeille_upload("releve.pdf", b"not a pdf")
    assert abeille_upload("../../releve.pdf", b"%PDF-1.7").filename == "releve.pdf"


def test_fetchable_source_uses_its_fetcher(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    monkeypatch.setitem(
        pipeline.FETCHERS,
        "mon_petit_placement",
        lambda *args: calls.append(args) or [],
    )

    update_source(session, "mon_petit_placement", None, NOW, tmp_path, tmp_path)

    assert len(calls) == 1


def test_runner_records_a_successful_run(engine: Engine) -> None:
    runner = Runner(engine)

    run = runner.submit(
        "credit_agricole", RunTrigger.UPLOAD, credit_agricole_upload(SYNTHESIS_JSON)
    )
    runner.wait()

    with Session(engine) as session:
        done = session.get(IngestionRun, run.id)
        assert done.status == RunStatus.SUCCESS
        assert done.finished_at is not None


def test_runner_records_the_error_of_a_failed_run(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(*_args):
        raise RuntimeError("extranet down")

    monkeypatch.setitem(pipeline.FETCHERS, "inter_gestion", failing)
    runner = Runner(engine)

    run = runner.submit("inter_gestion", RunTrigger.MANUAL)
    runner.wait()

    with Session(engine) as session:
        done = session.get(IngestionRun, run.id)
        assert done.status == RunStatus.FAILED
        assert done.detail == "RuntimeError: extranet down"


def test_a_running_source_cannot_be_started_again(engine: Engine) -> None:
    runner = Runner(engine)
    with Session(engine) as session:
        session.add(IngestionRun(source="abeille", trigger=RunTrigger.MANUAL))
        session.commit()

    with pytest.raises(SourceBusyError):
        runner.submit("abeille", RunTrigger.MANUAL)


def test_runs_left_running_by_a_restart_are_marked_failed(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(IngestionRun(source="abeille", trigger=RunTrigger.MANUAL))
        session.commit()

    Runner(engine)

    with Session(engine) as session:
        [run] = session.exec(select(IngestionRun)).all()
        assert run.status == RunStatus.FAILED

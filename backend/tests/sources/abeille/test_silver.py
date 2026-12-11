from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.models import (
    BronzeDocument,
    SilverAbeillePosition,
    SilverAbeilleStatement,
    SilverLoad,
    SilverLoadStatus,
)
from money_tracker_backend.sources.abeille.silver import load_silver
from money_tracker_backend.sources.abeille.statement import (
    UnsupportedDocumentError,
    parse_statement,
)
from tests.sources.abeille.fixtures import STATEMENT_TEXT
from tests.sources.bronze_helpers import land

INGESTED_AT = datetime(2026, 12, 12, 8, 0, tzinfo=UTC)
STATEMENT = parse_statement(STATEMENT_TEXT)


def _parse(path: Path):
    if path.read_bytes() == b"other":
        raise UnsupportedDocumentError("Not an Abeille Vie statement")
    return STATEMENT


def _load_statuses(session: Session) -> list[tuple[SilverLoadStatus, str | None]]:
    return [
        (row.status, row.detail)
        for row in session.exec(select(SilverLoad).order_by(SilverLoad.id))
    ]


def test_load_statement_and_positions(session: Session, tmp_path: Path) -> None:
    document = land(session, tmp_path, "abeille", "document (4).pdf", b"statement")

    loaded = load_silver(session, tmp_path, _parse, now=lambda: INGESTED_AT)

    assert loaded == 1
    session.expire_all()
    statement = session.exec(select(SilverAbeilleStatement)).one()
    assert statement.bronze_document_id == document.id
    assert statement.surrender_value_cents == 1200002
    positions = session.exec(select(SilverAbeillePosition)).all()
    assert len(positions) == 4
    assert {p.statement_id for p in positions} == {statement.id}
    assert {row.ingested_at for row in [statement, *positions]} == {INGESTED_AT}


def test_load_skips_loaded_documents(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "abeille", "document (4).pdf", b"statement")

    load_silver(session, tmp_path, _parse)

    assert load_silver(session, tmp_path, _parse) == 0
    assert len(session.exec(select(SilverAbeilleStatement)).all()) == 1


def test_load_records_other_documents_as_skipped(
    session: Session, tmp_path: Path
) -> None:
    land(session, tmp_path, "abeille", "document (5).pdf", b"other")
    land(session, tmp_path, "abeille", "notes.txt", b"notes")

    assert load_silver(session, tmp_path, _parse) == 0
    assert _load_statuses(session) == [
        (SilverLoadStatus.SKIPPED, "Not an Abeille Vie statement"),
        (SilverLoadStatus.SKIPPED, "Not a PDF"),
    ]
    assert len(session.exec(select(BronzeDocument)).all()) == 2


def test_load_skips_same_statement_with_other_bytes(
    session: Session, tmp_path: Path
) -> None:
    land(session, tmp_path, "abeille", "document (4).pdf", b"statement")
    land(session, tmp_path, "abeille", "document (6).pdf", b"statement again")

    assert load_silver(session, tmp_path, _parse) == 1
    assert len(session.exec(select(SilverAbeilleStatement)).all()) == 1
    assert _load_statuses(session)[1][1].startswith("Same statement as bronze")

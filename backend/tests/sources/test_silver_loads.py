from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.models import BronzeDocument, SilverLoad, SilverLoadStatus
from money_tracker_backend.sources.silver_loads import (
    SkippedDocumentError,
    load_pending,
)
from tests.sources.bronze_helpers import land

INGESTED_AT = datetime(2026, 12, 12, 8, 0, tzinfo=UTC)


def _statuses(session: Session) -> list[tuple[str, SilverLoadStatus, str | None]]:
    rows = session.exec(
        select(BronzeDocument.original_filename, SilverLoad.status, SilverLoad.detail)
        .join(BronzeDocument)
        .order_by(SilverLoad.id)
    ).all()
    return [tuple(row) for row in rows]


def test_records_each_outcome_without_blocking_the_next_documents(
    session: Session, tmp_path: Path
) -> None:
    for name in ("a_broken.pdf", "b_other.pdf", "c_good.pdf"):
        land(session, tmp_path, "abeille", name, name.encode())

    def load(document: BronzeDocument, path: Path) -> None:
        if document.original_filename == "a_broken.pdf":
            raise ValueError("Pattern not found")
        if document.original_filename == "b_other.pdf":
            raise SkippedDocumentError("Not a statement")

    assert load_pending(session, tmp_path, "abeille", load, INGESTED_AT) == 1
    assert _statuses(session) == [
        ("a_broken.pdf", SilverLoadStatus.FAILED, "ValueError: Pattern not found"),
        ("b_other.pdf", SilverLoadStatus.SKIPPED, "Not a statement"),
        ("c_good.pdf", SilverLoadStatus.LOADED, None),
    ]
    assert {row.ingested_at for row in session.exec(select(SilverLoad))} == {
        INGESTED_AT
    }


def test_retries_failed_documents_only(session: Session, tmp_path: Path) -> None:
    for name in ("broken.pdf", "other.pdf", "good.pdf"):
        land(session, tmp_path, "abeille", name, name.encode())
    seen: list[str] = []

    def first_run(document: BronzeDocument, path: Path) -> None:
        if document.original_filename == "broken.pdf":
            raise ValueError("boom")
        if document.original_filename == "other.pdf":
            raise SkippedDocumentError("Not a statement")

    def second_run(document: BronzeDocument, path: Path) -> None:
        seen.append(document.original_filename)

    load_pending(session, tmp_path, "abeille", first_run, INGESTED_AT)

    assert load_pending(session, tmp_path, "abeille", second_run, INGESTED_AT) == 1
    assert seen == ["broken.pdf"]


def test_rolls_back_rows_of_a_failed_document(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "abeille", "broken.pdf", b"x")

    def load(document: BronzeDocument, path: Path) -> None:
        session.add(SilverLoad(bronze_document_id=document.id, status="loaded"))
        session.flush()
        raise ValueError("boom")

    load_pending(session, tmp_path, "abeille", load, INGESTED_AT)

    assert [s for _, s, _ in _statuses(session)] == [SilverLoadStatus.FAILED]


def test_ignores_other_sources(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "inter_gestion", "x.pdf", b"x")

    def load(document: BronzeDocument, path: Path) -> None:
        raise AssertionError("must not be called")

    assert load_pending(session, tmp_path, "abeille", load, INGESTED_AT) == 0

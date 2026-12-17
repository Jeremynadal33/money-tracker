from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.models import (
    SilverArkeaReimHolding,
    SilverArkeaReimOperation,
    SilverArkeaReimSnapshot,
)
from money_tracker_backend.sources.arkea_reim.silver import load_silver
from tests.sources.arkea_reim.fixtures import SNAPSHOT
from tests.sources.bronze_helpers import land

INGESTED_AT = datetime(2026, 12, 17, 8, 0, tzinfo=UTC)


def test_load_snapshot(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "arkea_reim", "snapshot.json", SNAPSHOT.encode())

    loaded = load_silver(session, tmp_path, now=lambda: INGESTED_AT)

    assert loaded == 1
    snapshot = session.exec(select(SilverArkeaReimSnapshot)).one()
    assert session.exec(select(SilverArkeaReimHolding)).one().snapshot_id == snapshot.id
    assert (
        session.exec(select(SilverArkeaReimOperation)).one().amount_cents == 3_999_600
    )


def test_skip_other_documents(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "arkea_reim", "notes.json", b"{}")

    assert load_silver(session, tmp_path) == 0

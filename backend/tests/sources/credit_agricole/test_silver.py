from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.models import (
    SilverCreditAgricoleBalance,
    SilverLoad,
    SilverLoadStatus,
)
from money_tracker_backend.sources.credit_agricole.silver import load_silver
from tests.sources.bronze_helpers import LANDED_AT, land
from tests.sources.credit_agricole.fixtures import SYNTHESIS_JSON

INGESTED_AT = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)


def test_load_balances_stamped_with_the_landing_time(
    session: Session, tmp_path: Path
) -> None:
    land(session, tmp_path, "credit_agricole", "data.json", SYNTHESIS_JSON.encode())

    assert load_silver(session, tmp_path, now=lambda: INGESTED_AT) == 1
    session.expire_all()
    rows = session.exec(select(SilverCreditAgricoleBalance)).all()
    assert len(rows) == 5
    assert {row.captured_at for row in rows} == {LANDED_AT}
    assert {row.ingested_at for row in rows} == {INGESTED_AT}


def test_load_skips_files_that_are_not_summaries(
    session: Session, tmp_path: Path
) -> None:
    land(session, tmp_path, "credit_agricole", "page.html", b"<html></html>")
    land(session, tmp_path, "credit_agricole", "image.png", b"\x89PNG\xff\xfe")

    assert load_silver(session, tmp_path) == 0
    statuses = {row.status for row in session.exec(select(SilverLoad))}
    assert statuses == {SilverLoadStatus.SKIPPED}

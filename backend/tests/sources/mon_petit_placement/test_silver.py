from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.models import (
    SilverLoad,
    SilverLoadStatus,
    SilverMonPetitPlacementAccount,
    SilverMonPetitPlacementPosition,
)
from money_tracker_backend.sources.mon_petit_placement.bronze import fetch_bronze
from money_tracker_backend.sources.mon_petit_placement.client import (
    MonPetitPlacementClient,
)
from money_tracker_backend.sources.mon_petit_placement.silver import load_silver
from tests.sources.bronze_helpers import land
from tests.sources.mon_petit_placement.fake_api import FakeApi, make_http
from tests.sources.mon_petit_placement.fixtures import ACCOUNT_PATH

INGESTED_AT = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)


def _fetch(session: Session, bronze_dir: Path, fake: FakeApi, at: datetime) -> None:
    client = MonPetitPlacementClient(make_http(fake))
    client.login("me@example.com", "secret")
    fetch_bronze(client, session, bronze_dir, at)


def test_load_account_and_positions(session: Session, tmp_path: Path) -> None:
    _fetch(session, tmp_path, FakeApi(), datetime(2026, 12, 12, 9, 0, tzinfo=UTC))

    assert load_silver(session, tmp_path, now=lambda: INGESTED_AT) == 1
    session.expire_all()
    account = session.exec(select(SilverMonPetitPlacementAccount)).one()
    assert account.value_cents == 300001
    positions = session.exec(select(SilverMonPetitPlacementPosition)).all()
    assert [p.product_slug for p in positions] == ["fonds-alpha-c", "fonds-beta-r"]
    assert {p.account_snapshot_id for p in positions} == {account.id}
    assert {row.ingested_at for row in [account, *positions]} == {INGESTED_AT}


def test_load_skips_snapshots_of_the_same_valuation(
    session: Session, tmp_path: Path
) -> None:
    fake = FakeApi()
    _fetch(session, tmp_path, fake, datetime(2026, 12, 12, 9, 0, tzinfo=UTC))
    fake.responses[ACCOUNT_PATH]["lifecycleStatus"] = "changed-meanwhile"
    _fetch(session, tmp_path, fake, datetime(2026, 12, 12, 9, 5, tzinfo=UTC))

    assert load_silver(session, tmp_path) == 1
    assert len(session.exec(select(SilverMonPetitPlacementAccount)).all()) == 1
    statuses = [row.status for row in session.exec(select(SilverLoad))]
    assert statuses == [SilverLoadStatus.LOADED, SilverLoadStatus.SKIPPED]


def test_load_skips_other_documents(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "mon_petit_placement", "notes.txt", b"x")

    assert load_silver(session, tmp_path) == 0
    assert session.exec(select(SilverLoad)).one().status == SilverLoadStatus.SKIPPED

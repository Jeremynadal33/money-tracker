import json
from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session

from money_tracker_backend.models import BronzeChannel
from money_tracker_backend.sources.mon_petit_placement.bronze import fetch_bronze
from money_tracker_backend.sources.mon_petit_placement.client import (
    MonPetitPlacementClient,
)
from tests.sources.mon_petit_placement.fake_api import FakeApi, make_http
from tests.sources.mon_petit_placement.fixtures import ACCOUNT_ID, ACCOUNT_PATH

NOW = datetime(2026, 12, 12, 9, 30, tzinfo=UTC)


def _client() -> MonPetitPlacementClient:
    client = MonPetitPlacementClient(make_http(FakeApi()))
    client.login("me@example.com", "secret")
    return client


def test_fetch_lands_one_snapshot_per_account(session: Session, tmp_path: Path) -> None:
    [document] = fetch_bronze(_client(), session, tmp_path, NOW)

    assert document.relative_path == (
        f"mon_petit_placement/2026-12-12T093000Z/account_{ACCOUNT_ID}.json"
    )
    assert document.channel == BronzeChannel.HTTP_FETCH
    assert document.source_url == f"https://api.monpetitplacement.fr{ACCOUNT_PATH}"
    content = json.loads((tmp_path / document.relative_path).read_text())
    assert content["account"] == ACCOUNT_PATH


def test_fetch_skips_unchanged_snapshots(session: Session, tmp_path: Path) -> None:
    fetch_bronze(_client(), session, tmp_path, NOW)

    later = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
    assert fetch_bronze(_client(), session, tmp_path, later) == []

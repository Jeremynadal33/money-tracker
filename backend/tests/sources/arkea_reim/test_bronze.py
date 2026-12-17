import json
from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session

from money_tracker_backend.sources.arkea_reim.bronze import fetch_bronze
from money_tracker_backend.sources.arkea_reim.client import ArkeaReimClient
from tests.sources.arkea_reim.fake_api import FakeApi, make_http

NOW = datetime(2026, 12, 17, 9, 30, tzinfo=UTC)


def _client() -> ArkeaReimClient:
    client = ArkeaReimClient(make_http(FakeApi()))
    client.login("me@example.com", "secret")
    return client


def test_fetch_lands_one_snapshot(session: Session, tmp_path: Path) -> None:
    [document] = fetch_bronze(_client(), session, tmp_path, NOW)

    assert document.relative_path == "arkea_reim/2026-12-17T093000Z/snapshot.json"
    content = json.loads((tmp_path / document.relative_path).read_text())
    assert sorted(content) == ["assets", "financial_history"]


def test_fetch_skips_unchanged_snapshots(session: Session, tmp_path: Path) -> None:
    fetch_bronze(_client(), session, tmp_path, NOW)

    later = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)
    assert fetch_bronze(_client(), session, tmp_path, later) == []

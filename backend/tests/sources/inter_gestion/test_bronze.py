import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from money_tracker_backend.sources.inter_gestion.bronze import fetch_bronze
from money_tracker_backend.sources.inter_gestion.client import InterGestionClient
from tests.sources.inter_gestion.fake_extranet import FakeExtranet, make_http

DAY = date(2026, 12, 11)
NOW = datetime(2026, 12, 11, 9, 30, tzinfo=UTC)


def logged_in_client(fake: FakeExtranet) -> InterGestionClient:
    client = InterGestionClient(make_http(fake), poll_delay_seconds=0)
    client.login("me@example.com", "secret")
    return client


def test_fetch_saves_page_and_statements_with_metadata(tmp_path: Path) -> None:
    fake = FakeExtranet(["1", "2"])

    saved = fetch_bronze(logged_in_client(fake), tmp_path, DAY, NOW)

    run_dir = tmp_path / "inter_gestion" / "2026-12-11T093000Z"
    assert [p.parent for p in saved] == [run_dir, run_dir]
    assert (run_dir / "souscriptions.html").exists()
    for path in saved:
        metadata = json.loads(path.with_name(path.name + ".meta.json").read_text())
        assert metadata["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert metadata["url"].endswith(path.name)
        assert metadata["fetched_at"] == NOW.isoformat()


def test_fetch_skips_statements_already_in_bronze(tmp_path: Path) -> None:
    fake = FakeExtranet(["1"])
    name = fake.add_statement("1", DAY)
    earlier = tmp_path / "inter_gestion" / "2026-12-11"
    earlier.mkdir(parents=True)
    (earlier / name).write_bytes(b"%PDF")

    assert fetch_bronze(logged_in_client(fake), tmp_path, DAY, NOW) == []


def test_fetch_warns_about_lines_without_statement(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    fake = FakeExtranet(["1", "40003"], without_statement_ids=("40003",))

    saved = fetch_bronze(logged_in_client(fake), tmp_path, DAY, NOW)

    assert [p.name.split("_")[3] for p in saved] == ["1"]
    assert "No statement available for subscription 40003" in caplog.text

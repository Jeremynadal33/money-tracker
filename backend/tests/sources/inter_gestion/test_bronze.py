from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from sqlmodel import Session, select

from money_tracker_backend.models import BronzeChannel, BronzeDocument
from money_tracker_backend.sources.inter_gestion.bronze import fetch_bronze
from money_tracker_backend.sources.inter_gestion.client import InterGestionClient
from tests.sources.bronze_helpers import land
from tests.sources.inter_gestion.fake_extranet import FakeExtranet, make_http

DAY = date(2026, 12, 11)
NOW = datetime(2026, 12, 11, 9, 30, tzinfo=UTC)


def logged_in_client(fake: FakeExtranet) -> InterGestionClient:
    client = InterGestionClient(make_http(fake), poll_delay_seconds=0)
    client.login("me@example.com", "secret")
    return client


def test_fetch_lands_page_and_statements(session: Session, tmp_path: Path) -> None:
    fake = FakeExtranet(["1", "2"])

    landed = fetch_bronze(logged_in_client(fake), session, tmp_path, DAY, NOW)

    run_dir = "inter_gestion/2026-12-11T093000Z"
    assert [d.relative_path.rsplit("/", 1)[0] for d in landed] == [run_dir, run_dir]
    for document in landed:
        assert document.channel == BronzeChannel.HTTP_FETCH
        assert document.source_url.endswith(document.original_filename)
        assert document.landed_at == NOW
    page = session.exec(
        select(BronzeDocument).where(
            BronzeDocument.original_filename == "souscriptions.html"
        )
    ).one()
    assert page.relative_path == f"{run_dir}/souscriptions.html"
    assert page.media_type == "text/html"


def test_fetch_skips_statements_already_in_bronze(
    session: Session, tmp_path: Path
) -> None:
    fake = FakeExtranet(["1"])
    name = fake.add_statement("1", DAY)
    land(session, tmp_path, "inter_gestion", name, b"%PDF")

    assert fetch_bronze(logged_in_client(fake), session, tmp_path, DAY, NOW) == []


def test_fetch_warns_about_lines_without_statement(
    session: Session, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    fake = FakeExtranet(["1", "40003"], without_statement_ids=("40003",))

    landed = fetch_bronze(logged_in_client(fake), session, tmp_path, DAY, NOW)

    assert [d.original_filename.split("_")[3] for d in landed] == ["1"]
    assert "No statement available for subscription 40003" in caplog.text

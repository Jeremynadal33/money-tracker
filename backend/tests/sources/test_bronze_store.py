import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlmodel import Session, select

from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import BronzeChannel, BronzeDocument
from money_tracker_backend.sources.bronze_store import (
    land_file,
    land_inbox,
    sync_bronze_index,
)
from tests.sources.bronze_helpers import LANDED_AT, land

REBUILT_AT = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)


def test_land_file_writes_file_sidecar_and_row(
    session: Session, tmp_path: Path
) -> None:
    document = land_file(
        session,
        tmp_path,
        "inter_gestion",
        "Releve_Situation_LIFE_1.pdf",
        b"%PDF-1",
        BronzeChannel.HTTP_FETCH,
        LANDED_AT,
        source_url="https://example.com/files/Releve_Situation_LIFE_1.pdf",
    )

    path = tmp_path / "inter_gestion/2026-12-11T093000Z/Releve_Situation_LIFE_1.pdf"
    assert path.read_bytes() == b"%PDF-1"
    assert document is not None
    assert document.relative_path == (
        "inter_gestion/2026-12-11T093000Z/Releve_Situation_LIFE_1.pdf"
    )
    assert document.size_bytes == 6
    assert document.media_type == "application/pdf"
    assert document.ingested_at == LANDED_AT
    sidecar = json.loads(path.with_name(path.name + ".meta.json").read_text())
    assert sidecar == {
        "source": "inter_gestion",
        "original_filename": "Releve_Situation_LIFE_1.pdf",
        "sha256": hashlib.sha256(b"%PDF-1").hexdigest(),
        "size_bytes": 6,
        "media_type": "application/pdf",
        "channel": "http_fetch",
        "source_url": "https://example.com/files/Releve_Situation_LIFE_1.pdf",
        "landed_at": "2026-12-11T09:30:00Z",
    }
    assert not list(tmp_path.glob("**/*.part"))


def test_land_file_ignores_known_content(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "abeille", "document (4).pdf", b"same")

    again = land_file(
        session,
        tmp_path,
        "abeille",
        "document (5).pdf",
        b"same",
        BronzeChannel.MANUAL_DROP,
        REBUILT_AT,
    )

    assert again is None
    assert len(session.exec(select(BronzeDocument)).all()) == 1
    assert not (tmp_path / "abeille" / "2026-12-20T080000Z").exists()


def test_land_inbox_moves_dropped_files(session: Session, tmp_path: Path) -> None:
    bronze_dir, inbox = tmp_path / "bronze", tmp_path / "inbox" / "abeille"
    inbox.mkdir(parents=True)
    (inbox / "document (4).pdf").write_bytes(b"new")
    (inbox / "document (5).pdf").write_bytes(b"known")
    (inbox / ".DS_Store").write_bytes(b"x")
    land(session, bronze_dir, "abeille", "old.pdf", b"known")

    landed = land_inbox(session, bronze_dir, tmp_path / "inbox", "abeille", REBUILT_AT)

    assert [d.original_filename for d in landed] == ["document (4).pdf"]
    assert landed[0].channel == BronzeChannel.MANUAL_DROP
    assert [p.name for p in inbox.iterdir()] == [".DS_Store"]


def test_land_inbox_without_inbox_directory(session: Session, tmp_path: Path) -> None:
    assert land_inbox(session, tmp_path, tmp_path / "inbox", "abeille", LANDED_AT) == []


def test_sync_rebuilds_the_index_from_sidecars(
    session: Session, tmp_path: Path
) -> None:
    original = land(session, tmp_path, "abeille", "document (4).pdf", b"content")
    session.refresh(original)
    engine = get_engine("sqlite://")
    init_db(engine)

    with Session(engine) as rebuilt:
        assert sync_bronze_index(rebuilt, tmp_path, REBUILT_AT) == 1
        assert sync_bronze_index(rebuilt, tmp_path, REBUILT_AT) == 0
        document = rebuilt.exec(select(BronzeDocument)).one()

    assert document.model_dump(exclude={"id", "ingested_at"}) == original.model_dump(
        exclude={"id", "ingested_at"}
    )
    assert document.ingested_at == REBUILT_AT


def test_sync_ignores_files_without_sidecar(
    session: Session, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    orphan = tmp_path / "abeille" / "2026-12-11" / "orphan.pdf"
    orphan.parent.mkdir(parents=True)
    orphan.write_bytes(b"x")

    assert sync_bronze_index(session, tmp_path, REBUILT_AT) == 0
    assert "no .meta.json sidecar: abeille/2026-12-11/orphan.pdf" in caplog.text


def test_sync_rejects_files_changed_after_landing(
    session: Session, tmp_path: Path
) -> None:
    document = land(session, tmp_path, "abeille", "document (4).pdf", b"content")
    (tmp_path / document.relative_path).write_bytes(b"tampered")
    engine = get_engine("sqlite://")
    init_db(engine)

    with Session(engine) as rebuilt, pytest.raises(ValueError, match="sha256"):
        sync_bronze_index(rebuilt, tmp_path, REBUILT_AT)

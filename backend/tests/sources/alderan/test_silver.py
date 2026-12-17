from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.models import (
    SilverAlderanAttestation,
    SilverAlderanHolding,
    SilverAlderanOperation,
    SilverLoad,
    SilverLoadStatus,
)
from money_tracker_backend.sources.alderan.attestation import (
    UnsupportedDocumentError,
    parse_attestation,
)
from money_tracker_backend.sources.alderan.silver import load_silver
from tests.sources.alderan.fixtures import ATTESTATION_TEXT
from tests.sources.bronze_helpers import land

INGESTED_AT = datetime(2026, 12, 17, 8, 0, tzinfo=UTC)
ATTESTATION = parse_attestation(ATTESTATION_TEXT)


def _parse(path: Path):
    if path.read_bytes() == b"other":
        raise UnsupportedDocumentError("Not an Alderan holding attestation")
    return ATTESTATION


def test_load_attestation(session: Session, tmp_path: Path) -> None:
    document = land(session, tmp_path, "alderan", "attestation.pdf", b"attestation")

    loaded = load_silver(session, tmp_path, _parse, now=lambda: INGESTED_AT)

    assert loaded == 1
    session.expire_all()
    attestation = session.exec(select(SilverAlderanAttestation)).one()
    assert attestation.bronze_document_id == document.id
    assert attestation.investor_number == "ALDE202601000001"
    assert len(session.exec(select(SilverAlderanHolding)).all()) == 1
    operation = session.exec(select(SilverAlderanOperation)).one()
    assert operation.attestation_id == attestation.id
    assert operation.is_co_subscription


def test_skip_duplicates_and_other_documents(session: Session, tmp_path: Path) -> None:
    land(session, tmp_path, "alderan", "a.pdf", b"attestation")
    land(session, tmp_path, "alderan", "b.pdf", b"same attestation again")
    land(session, tmp_path, "alderan", "c.pdf", b"other")

    assert load_silver(session, tmp_path, _parse) == 1

    statuses = [row.status for row in session.exec(select(SilverLoad))]
    assert sorted(statuses) == sorted(
        [SilverLoadStatus.LOADED] + 2 * [SilverLoadStatus.SKIPPED]
    )

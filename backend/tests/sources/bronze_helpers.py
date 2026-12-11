from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session

from money_tracker_backend.models import BronzeChannel, BronzeDocument
from money_tracker_backend.sources.bronze_store import land_file

LANDED_AT = datetime(2026, 12, 11, 9, 30, tzinfo=UTC)


def land(
    session: Session,
    bronze_dir: Path,
    source: str,
    filename: str,
    content: bytes,
    landed_at: datetime = LANDED_AT,
) -> BronzeDocument:
    document = land_file(
        session,
        bronze_dir,
        source,
        filename,
        content,
        BronzeChannel.MANUAL_DROP,
        landed_at,
    )
    assert document is not None
    return document

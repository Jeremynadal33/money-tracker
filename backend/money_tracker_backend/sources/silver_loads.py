"""Run a silver loader over the bronze documents of a source not loaded yet.

Each document is loaded in its own transaction and its outcome is recorded in
silver_load, so one bad file neither blocks the others nor gets silently retried
forever without a trace.
"""

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlmodel import Session, col, select

from money_tracker_backend.models import (
    BronzeDocument,
    SilverLoad,
    SilverLoadStatus,
)

logger = logging.getLogger(__name__)


class SkippedDocumentError(Exception):
    """The document is valid bronze but has nothing to load into silver."""


def load_pending(
    session: Session,
    bronze_dir: Path,
    source: str,
    load: Callable[[BronzeDocument, Path], None],
    ingested_at: datetime,
) -> int:
    """Return the number of documents newly loaded."""
    final = select(SilverLoad.bronze_document_id).where(
        col(SilverLoad.status).in_([SilverLoadStatus.LOADED, SilverLoadStatus.SKIPPED])
    )
    pending = session.exec(
        select(BronzeDocument)
        .where(BronzeDocument.source == source)
        .where(col(BronzeDocument.id).not_in(final))
        .order_by(BronzeDocument.relative_path)
    ).all()
    loaded = 0
    for document in pending:
        document_id, relative_path = document.id, document.relative_path
        try:
            load(document, bronze_dir / relative_path)
        except SkippedDocumentError as skip:
            session.rollback()
            _record(
                session, document_id, ingested_at, SilverLoadStatus.SKIPPED, str(skip)
            )
            logger.warning("Skipped %s: %s", relative_path, skip)
        except Exception as error:
            session.rollback()
            _record(
                session,
                document_id,
                ingested_at,
                SilverLoadStatus.FAILED,
                f"{type(error).__name__}: {error}",
            )
            logger.exception("Failed to load %s", relative_path)
        else:
            _record(session, document_id, ingested_at, SilverLoadStatus.LOADED, None)
            loaded += 1
            logger.info("Loaded %s", relative_path)
    return loaded


def _record(
    session: Session,
    document_id: int,
    ingested_at: datetime,
    status: SilverLoadStatus,
    detail: str | None,
) -> None:
    session.add(
        SilverLoad(
            bronze_document_id=document_id,
            status=status,
            detail=detail,
            ingested_at=ingested_at,
        )
    )
    session.commit()

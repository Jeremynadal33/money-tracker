"""Silver layer: parse the Arkéa REIM snapshots landed in bronze.

Usage: uv run python -m money_tracker_backend.sources.arkea_reim.silver
"""

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import (
    BronzeDocument,
    SilverArkeaReimHolding,
    SilverArkeaReimOperation,
    SilverArkeaReimSnapshot,
)
from money_tracker_backend.models.technical import utc_now
from money_tracker_backend.sources.arkea_reim.snapshot import Snapshot, parse_snapshot
from money_tracker_backend.sources.bronze_store import sync_bronze_index
from money_tracker_backend.sources.silver_loads import (
    SkippedDocumentError,
    load_pending,
)

SOURCE = "arkea_reim"
SNAPSHOT_FILENAME = "snapshot.json"

logger = logging.getLogger(__name__)


def load_silver(
    session: Session,
    bronze_dir: Path,
    now: Callable[[], datetime] = utc_now,
) -> int:
    """Return the number of bronze documents newly loaded into silver."""
    ingested_at = now()
    sync_bronze_index(session, bronze_dir, ingested_at)

    def load(document: BronzeDocument, path: Path) -> None:
        if document.original_filename != SNAPSHOT_FILENAME:
            raise SkippedDocumentError("Not an Arkéa REIM snapshot")
        load_silver_snapshot(
            session, document, parse_snapshot(path.read_text()), ingested_at
        )

    return load_pending(session, bronze_dir, SOURCE, load, ingested_at)


def load_silver_snapshot(
    session: Session,
    document: BronzeDocument,
    snapshot: Snapshot,
    ingested_at: datetime,
) -> SilverArkeaReimSnapshot:
    duplicate = session.exec(
        select(SilverArkeaReimSnapshot).where(
            SilverArkeaReimSnapshot.valued_on == snapshot.valued_on
        )
    ).first()
    if duplicate:
        raise SkippedDocumentError(
            f"Same valuation as bronze document {duplicate.bronze_document_id}"
        )
    row = SilverArkeaReimSnapshot(
        bronze_document_id=document.id,
        valued_on=snapshot.valued_on,
        ingested_at=ingested_at,
    )
    session.add(row)
    session.flush()
    session.add_all(
        SilverArkeaReimHolding(
            snapshot_id=row.id,
            product_id=holding.product_id,
            product_code=holding.product_code,
            product_name=holding.product_name,
            property_nature=holding.property_nature,
            units=holding.units,
            unit_value=holding.unit_value,
            value_cents=holding.value_cents,
            ingested_at=ingested_at,
        )
        for holding in snapshot.holdings
    )
    session.add_all(
        SilverArkeaReimOperation(
            snapshot_id=row.id,
            product_id=operation.product_id,
            product_name=operation.product_name,
            operation_date=operation.operation_date,
            label=operation.label,
            kind=operation.kind,
            amount_cents=operation.amount_cents,
            ingested_at=ingested_at,
        )
        for operation in snapshot.operations
    )
    return row


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        loaded = load_silver(session, settings.bronze_dir)
    logger.info("%d new bronze document(s) loaded", loaded)


if __name__ == "__main__":
    main()

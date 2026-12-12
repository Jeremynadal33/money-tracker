"""Silver layer: parse Mon Petit Placement account snapshots landed in bronze.

Usage: uv run python -m money_tracker_backend.sources.mon_petit_placement.silver
"""

import logging
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import (
    BronzeDocument,
    SilverMonPetitPlacementAccount,
    SilverMonPetitPlacementPosition,
)
from money_tracker_backend.models.technical import utc_now
from money_tracker_backend.sources.bronze_store import sync_bronze_index
from money_tracker_backend.sources.mon_petit_placement.snapshot import (
    AccountSnapshot,
    parse_snapshot,
)
from money_tracker_backend.sources.silver_loads import (
    SkippedDocumentError,
    load_pending,
)

SOURCE = "mon_petit_placement"
SNAPSHOT_RE = re.compile(r"^account_[0-9a-f-]+\.json$")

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
        if not SNAPSHOT_RE.match(document.original_filename):
            raise SkippedDocumentError("Not a Mon Petit Placement account snapshot")
        load_silver_snapshot(
            session, document, parse_snapshot(path.read_text()), ingested_at
        )

    return load_pending(session, bronze_dir, SOURCE, load, ingested_at)


def load_silver_snapshot(
    session: Session,
    document: BronzeDocument,
    snapshot: AccountSnapshot,
    ingested_at: datetime,
) -> SilverMonPetitPlacementAccount:
    duplicate = session.exec(
        select(SilverMonPetitPlacementAccount).where(
            SilverMonPetitPlacementAccount.account_id == snapshot.account_id,
            SilverMonPetitPlacementAccount.valued_on == snapshot.valued_on,
        )
    ).first()
    if duplicate:
        raise SkippedDocumentError(
            f"Same valuation as bronze document {duplicate.bronze_document_id}"
        )
    row = SilverMonPetitPlacementAccount(
        bronze_document_id=document.id,
        account_id=snapshot.account_id,
        account_reference=snapshot.account_reference,
        provider=snapshot.provider,
        contract_type=snapshot.contract_type,
        management_mode=snapshot.management_mode,
        status=snapshot.status,
        effective_date=snapshot.effective_date,
        valued_on=snapshot.valued_on,
        value_cents=snapshot.value_cents,
        invested_cents=snapshot.invested_cents,
        repurchased_cents=snapshot.repurchased_cents,
        gain_cents=snapshot.gain_cents,
        performance_percent=snapshot.performance_percent,
        annualized_performance_percent=snapshot.annualized_performance_percent,
        ingested_at=ingested_at,
    )
    session.add(row)
    session.flush()
    session.add_all(
        SilverMonPetitPlacementPosition(
            account_snapshot_id=row.id,
            product_name=position.product_name,
            product_slug=position.product_slug,
            compartment=position.compartment,
            valued_on=position.valued_on,
            value_cents=position.value_cents,
            invested_cents=position.invested_cents,
            repurchased_cents=position.repurchased_cents,
            units=position.units,
            average_acquisition_price=position.average_acquisition_price,
            performance_percent=position.performance_percent,
            ingested_at=ingested_at,
        )
        for position in snapshot.positions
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

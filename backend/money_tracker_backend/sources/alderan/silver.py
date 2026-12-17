"""Silver layer: parse the Alderan attestations landed in bronze.

Usage: uv run python -m money_tracker_backend.sources.alderan.silver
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
    SilverAlderanAttestation,
    SilverAlderanHolding,
    SilverAlderanOperation,
)
from money_tracker_backend.models.technical import utc_now
from money_tracker_backend.sources.alderan.attestation import (
    Attestation,
    UnsupportedDocumentError,
    parse_attestation_pdf,
)
from money_tracker_backend.sources.bronze_store import sync_bronze_index
from money_tracker_backend.sources.silver_loads import (
    SkippedDocumentError,
    load_pending,
)

SOURCE = "alderan"

logger = logging.getLogger(__name__)


def load_silver(
    session: Session,
    bronze_dir: Path,
    parse_attestation: Callable[[Path], Attestation] = parse_attestation_pdf,
    now: Callable[[], datetime] = utc_now,
) -> int:
    """Return the number of bronze documents newly loaded into silver."""
    ingested_at = now()
    sync_bronze_index(session, bronze_dir, ingested_at)

    def load(document: BronzeDocument, path: Path) -> None:
        if document.media_type != "application/pdf":
            raise SkippedDocumentError("Not a PDF")
        try:
            attestation = parse_attestation(path)
        except UnsupportedDocumentError as error:
            raise SkippedDocumentError(str(error)) from error
        load_silver_attestation(session, document, attestation, ingested_at)

    return load_pending(session, bronze_dir, SOURCE, load, ingested_at)


def load_silver_attestation(
    session: Session,
    document: BronzeDocument,
    attestation: Attestation,
    ingested_at: datetime,
) -> SilverAlderanAttestation:
    duplicate = session.exec(
        select(SilverAlderanAttestation).where(
            SilverAlderanAttestation.investor_number == attestation.investor_number,
            SilverAlderanAttestation.attested_on == attestation.attested_on,
        )
    ).first()
    if duplicate:
        raise SkippedDocumentError(
            f"Same attestation as bronze document {duplicate.bronze_document_id}"
        )
    row = SilverAlderanAttestation(
        bronze_document_id=document.id,
        investor_number=attestation.investor_number,
        attested_on=attestation.attested_on,
        ingested_at=ingested_at,
    )
    session.add(row)
    session.flush()
    session.add_all(
        SilverAlderanHolding(
            attestation_id=row.id,
            fund=holding.fund,
            investment_type=holding.investment_type,
            shares=holding.shares,
            ingested_at=ingested_at,
        )
        for holding in attestation.holdings
    )
    session.add_all(
        SilverAlderanOperation(
            attestation_id=row.id,
            fund=operation.fund,
            investment_type=operation.investment_type,
            nature=operation.nature,
            shares=operation.shares,
            transaction_date=operation.transaction_date,
            enjoyment_date=operation.enjoyment_date,
            is_co_subscription=operation.is_co_subscription,
            ingested_at=ingested_at,
        )
        for operation in attestation.operations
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

"""Silver layer: parse the Abeille documents landed in bronze.

Dropped files keep their download name ("document (4).pdf"), so every PDF is
tried and documents that are not statements are recorded as skipped.

Usage: uv run python -m money_tracker_backend.sources.abeille.silver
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
    SilverAbeillePosition,
    SilverAbeilleStatement,
)
from money_tracker_backend.models.technical import utc_now
from money_tracker_backend.sources.abeille.statement import (
    Statement,
    UnsupportedDocumentError,
    parse_statement_pdf,
)
from money_tracker_backend.sources.bronze_store import sync_bronze_index
from money_tracker_backend.sources.silver_loads import (
    SkippedDocumentError,
    load_pending,
)

SOURCE = "abeille"

logger = logging.getLogger(__name__)


def load_silver(
    session: Session,
    bronze_dir: Path,
    parse_statement: Callable[[Path], Statement] = parse_statement_pdf,
    now: Callable[[], datetime] = utc_now,
) -> int:
    """Return the number of bronze documents newly loaded into silver."""
    ingested_at = now()
    sync_bronze_index(session, bronze_dir, ingested_at)

    def load(document: BronzeDocument, path: Path) -> None:
        if document.media_type != "application/pdf":
            raise SkippedDocumentError("Not a PDF")
        try:
            statement = parse_statement(path)
        except UnsupportedDocumentError as error:
            raise SkippedDocumentError(str(error)) from error
        load_silver_statement(session, document, statement, ingested_at)

    return load_pending(session, bronze_dir, SOURCE, load, ingested_at)


def load_silver_statement(
    session: Session,
    document: BronzeDocument,
    statement: Statement,
    ingested_at: datetime,
) -> SilverAbeilleStatement:
    duplicate = session.exec(
        select(SilverAbeilleStatement).where(
            SilverAbeilleStatement.contract_number == statement.contract_number,
            SilverAbeilleStatement.statement_date == statement.statement_date,
        )
    ).first()
    if duplicate:
        raise SkippedDocumentError(
            f"Same statement as bronze document {duplicate.bronze_document_id}"
        )
    row = SilverAbeilleStatement(
        bronze_document_id=document.id,
        statement_date=statement.statement_date,
        contract_name=statement.contract_name,
        contract_number=statement.contract_number,
        product_type=statement.product_type,
        effective_date=statement.effective_date,
        surrender_value_cents=statement.surrender_value_cents,
        net_premiums_cents=statement.net_premiums_cents,
        unrealized_gain_cents=statement.unrealized_gain_cents,
        advances_cents=statement.advances_cents,
        pending_payment_cents=statement.pending_payment_cents,
        pending_payment_date=statement.pending_payment_date,
        ingested_at=ingested_at,
    )
    session.add(row)
    session.flush()
    session.add_all(
        SilverAbeillePosition(
            statement_id=row.id,
            management_mode=position.management_mode,
            support=position.support,
            valuation_date=position.valuation_date,
            value_cents=position.value_cents,
            units=position.units,
            unit_value=position.unit_value,
            ingested_at=ingested_at,
        )
        for position in statement.positions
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

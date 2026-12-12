"""Silver layer: parse the Crédit Agricole account summaries landed in bronze.

Usage: uv run python -m money_tracker_backend.sources.credit_agricole.silver
"""

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlmodel import Session

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import BronzeDocument, SilverCreditAgricoleBalance
from money_tracker_backend.models.technical import utc_now
from money_tracker_backend.sources.bronze_store import sync_bronze_index
from money_tracker_backend.sources.credit_agricole.synthesis import (
    UnsupportedDocumentError,
    parse_synthesis,
)
from money_tracker_backend.sources.silver_loads import (
    SkippedDocumentError,
    load_pending,
)

SOURCE = "credit_agricole"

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
        try:
            balances = parse_synthesis(path.read_text())
        except (UnicodeDecodeError, UnsupportedDocumentError) as error:
            raise SkippedDocumentError(str(error)) from error
        # The summary carries no date: it is the state when the file was saved
        session.add_all(
            SilverCreditAgricoleBalance(
                bronze_document_id=document.id,
                captured_at=document.landed_at,
                family=balance.family,
                product_code=balance.product_code,
                product=balance.product,
                label=balance.label,
                account_number=balance.account_number,
                currency=balance.currency,
                balance_cents=balance.balance_cents,
                valued_on=balance.valued_on,
                ingested_at=ingested_at,
            )
            for balance in balances
        )

    return load_pending(session, bronze_dir, SOURCE, load, ingested_at)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        loaded = load_silver(session, settings.bronze_dir)
    logger.info("%d new bronze document(s) loaded", loaded)


if __name__ == "__main__":
    main()

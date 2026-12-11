"""Bronze layer: land the Abeille documents dropped in data/inbox/abeille/.

Usage: uv run python -m money_tracker_backend.sources.abeille.bronze
"""

import logging
from datetime import UTC, datetime

from sqlmodel import Session

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.sources.abeille.silver import SOURCE
from money_tracker_backend.sources.bronze_store import land_inbox, sync_bronze_index

logger = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    now = datetime.now(UTC)
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        sync_bronze_index(session, settings.bronze_dir, now)
        landed = land_inbox(
            session, settings.bronze_dir, settings.inbox_dir, SOURCE, now
        )
    logger.info("%d new document(s) landed", len(landed))


if __name__ == "__main__":
    main()

"""Reload the savings rates from reference/savings_rates.csv, replacing the table.

Products are named as the banks label them (libelle_produit_commercial at
Crédit Agricole). This overwrites the rates edited in the admin.

Usage: uv run python -m money_tracker_backend.reference.savings_rates
"""

import logging

from sqlmodel import Session

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.reference.csv_tables import SAVINGS_RATES, replace_from_csv

logger = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        loaded = replace_from_csv(
            session, SAVINGS_RATES, settings.REFERENCE_DIR / SAVINGS_RATES.filename
        )
    logger.info("%d savings rate(s) loaded", loaded)


if __name__ == "__main__":
    main()

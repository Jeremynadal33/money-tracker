"""Load the hand-maintained savings rates of reference/savings_rates.csv.

Products are named as the banks label them (libelle_produit_commercial at
Crédit Agricole). The table is replaced on each load, so the CSV stays the
only source of truth.

Usage: uv run python -m money_tracker_backend.reference.savings_rates
"""

import csv
import logging
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlmodel import Session, delete

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import ReferenceSavingsRate
from money_tracker_backend.models.technical import utc_now

COLUMNS = ["product", "effective_from", "rate_percent", "source"]

logger = logging.getLogger(__name__)


def read_savings_rates(path: Path) -> list[ReferenceSavingsRate]:
    with path.open(newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name} columns must be {COLUMNS}")
        rates = [
            ReferenceSavingsRate(
                product=row["product"],
                effective_from=date.fromisoformat(row["effective_from"]),
                rate_percent=Decimal(row["rate_percent"]),
                source=row["source"],
            )
            for row in reader
        ]
    keys = [(rate.product, rate.effective_from) for rate in rates]
    if len(set(keys)) != len(keys):
        raise ValueError(f"{path.name} has the same product and date twice")
    return rates


def load_savings_rates(
    session: Session, path: Path, now: Callable[[], datetime] = utc_now
) -> int:
    rates = read_savings_rates(path)
    ingested_at = now()
    session.exec(delete(ReferenceSavingsRate))
    for rate in rates:
        rate.ingested_at = ingested_at
    session.add_all(rates)
    session.commit()
    return len(rates)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        loaded = load_savings_rates(
            session, settings.REFERENCE_DIR / "savings_rates.csv"
        )
    logger.info("%d savings rate(s) loaded", loaded)


if __name__ == "__main__":
    main()

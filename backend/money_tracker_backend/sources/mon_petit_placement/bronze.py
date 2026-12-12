"""Bronze layer: land one snapshot per Mon Petit Placement account.

A snapshot bundles the raw API responses behind the account "details" page.

Usage: uv run python -m money_tracker_backend.sources.mon_petit_placement.bronze
Credentials come from MON_PETIT_PLACEMENT_EMAIL and MON_PETIT_PLACEMENT_PASSWORD,
plus the optional *_OR pair for a second login.
"""

import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlmodel import Session

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import BronzeChannel, BronzeDocument
from money_tracker_backend.sources.bronze_store import (
    MissingCredentialsError,
    land_file,
    sync_bronze_index,
)
from money_tracker_backend.sources.mon_petit_placement.client import (
    API_URL,
    MonPetitPlacementClient,
)
from money_tracker_backend.sources.mon_petit_placement.silver import SOURCE

logger = logging.getLogger(__name__)


def fetch_bronze(
    client: MonPetitPlacementClient,
    session: Session,
    bronze_dir: Path,
    now: datetime,
) -> list[BronzeDocument]:
    landed = []
    for account_path in client.account_paths():
        snapshot = client.account_snapshot(account_path)
        account_id = account_path.rsplit("/", 1)[-1]
        document = land_file(
            session,
            bronze_dir,
            SOURCE,
            f"account_{account_id}.json",
            json.dumps(snapshot, indent=2, ensure_ascii=False).encode(),
            BronzeChannel.HTTP_FETCH,
            now,
            source_url=f"{API_URL}{account_path}",
        )
        if document is None:
            logger.info("Same snapshot already in bronze for account %s", account_id)
            continue
        landed.append(document)
        logger.info("Landed %s", document.relative_path)
    return landed


def fetch(session: Session, bronze_dir: Path, now: datetime) -> list[BronzeDocument]:
    """Log in with each configured login and land the new snapshots."""
    logins = settings.mon_petit_placement_logins
    if not logins:
        raise MissingCredentialsError(
            "MON_PETIT_PLACEMENT_EMAIL and MON_PETIT_PLACEMENT_PASSWORD must be set"
        )
    landed = []
    with httpx.Client(timeout=30) as http:
        sync_bronze_index(session, bronze_dir, now)
        for email, password in logins:
            client = MonPetitPlacementClient(http)
            client.login(email, password.get_secret_value())
            landed += fetch_bronze(client, session, bronze_dir, now)
    logger.info("%d new snapshot(s) landed", len(landed))
    return landed


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    # httpx logs full URLs at INFO; keep the output focused on the landing
    logging.getLogger("httpx").setLevel(logging.WARNING)
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        try:
            fetch(session, settings.bronze_dir, datetime.now(UTC))
        except MissingCredentialsError as error:
            sys.exit(str(error))


if __name__ == "__main__":
    main()

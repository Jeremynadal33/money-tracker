"""Bronze layer: land one snapshot of the Arkéa REIM associate area.

A snapshot bundles the raw API responses behind the portfolio page.

Usage: uv run python -m money_tracker_backend.sources.arkea_reim.bronze
Credentials come from ARKEA_REIM_EMAIL and ARKEA_REIM_PASSWORD.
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
from money_tracker_backend.sources.arkea_reim.client import API_URL, ArkeaReimClient
from money_tracker_backend.sources.arkea_reim.silver import SNAPSHOT_FILENAME, SOURCE
from money_tracker_backend.sources.bronze_store import (
    MissingCredentialsError,
    land_file,
    sync_bronze_index,
)

logger = logging.getLogger(__name__)


def fetch_bronze(
    client: ArkeaReimClient,
    session: Session,
    bronze_dir: Path,
    now: datetime,
) -> list[BronzeDocument]:
    snapshot = {
        "assets": _without_export_time(client.assets()),
        "financial_history": client.financial_history(),
    }
    document = land_file(
        session,
        bronze_dir,
        SOURCE,
        SNAPSHOT_FILENAME,
        json.dumps(snapshot, indent=2, ensure_ascii=False).encode(),
        BronzeChannel.HTTP_FETCH,
        now,
        source_url=API_URL,
    )
    if document is None:
        logger.info("Same snapshot already in bronze")
        return []
    logger.info("Landed %s", document.relative_path)
    return [document]


def fetch(session: Session, bronze_dir: Path, now: datetime) -> list[BronzeDocument]:
    """Log in with the configured credentials and land the snapshot if it changed."""
    if not settings.ARKEA_REIM_EMAIL or not settings.ARKEA_REIM_PASSWORD:
        raise MissingCredentialsError(
            "ARKEA_REIM_EMAIL and ARKEA_REIM_PASSWORD must be set"
        )
    with httpx.Client(timeout=30) as http:
        sync_bronze_index(session, bronze_dir, now)
        client = ArkeaReimClient(http)
        client.login(
            settings.ARKEA_REIM_EMAIL, settings.ARKEA_REIM_PASSWORD.get_secret_value()
        )
        return fetch_bronze(client, session, bronze_dir, now)


def _without_export_time(assets: dict) -> dict:
    """The export time changes on every call: it would make each snapshot new."""
    return {
        **assets,
        "data": [
            {key: value for key, value in asset.items() if key != "export_date"}
            for asset in assets["data"]
        ],
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO)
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

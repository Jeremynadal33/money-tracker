"""Bronze layer: land raw Inter Gestion pages and statements into a new run directory.

Usage: uv run python -m money_tracker_backend.sources.inter_gestion.bronze [YYYY-MM-DD]
Credentials come from INTER_GESTION_EMAIL and INTER_GESTION_PASSWORD.
"""

import logging
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
from sqlmodel import Session, select

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import BronzeChannel, BronzeDocument
from money_tracker_backend.sources.bronze_store import (
    MissingCredentialsError,
    land_file,
    sync_bronze_index,
)
from money_tracker_backend.sources.inter_gestion.client import (
    EXTRANET_URL,
    InterGestionClient,
)
from money_tracker_backend.sources.inter_gestion.silver import (
    SOURCE,
    SUBSCRIPTIONS_PAGE,
)
from money_tracker_backend.sources.inter_gestion.subscriptions import (
    parse_subscriptions_page,
)

logger = logging.getLogger(__name__)


def fetch_bronze(
    client: InterGestionClient,
    session: Session,
    bronze_dir: Path,
    statement_date: date,
    now: datetime,
) -> list[BronzeDocument]:
    """Land the subscriptions page and any statement not yet in bronze.

    Returns the newly landed statements.
    """
    known = set(
        session.exec(
            select(BronzeDocument.original_filename).where(
                BronzeDocument.source == SOURCE
            )
        )
    )

    page = client.subscriptions_page()
    land_file(
        session,
        bronze_dir,
        SOURCE,
        SUBSCRIPTIONS_PAGE,
        page.encode(),
        BronzeChannel.HTTP_FETCH,
        now,
        source_url=f"{EXTRANET_URL}/souscriptions",
    )

    lines = parse_subscriptions_page(page)
    logger.info("%d subscription line(s) on the extranet", len(lines))
    for line in lines:
        if not line.has_statement:
            logger.warning(
                "No statement available for subscription %s (%s, enjoyment on %s)",
                line.subscription_number,
                line.product,
                line.enjoyment_date,
            )

    landed = []
    for subscription in client.list_subscriptions(page):
        remote = client.find_or_generate_statement(subscription, statement_date)
        if remote.name in known:
            logger.info("Already in bronze: %s", remote.name)
            continue
        document = land_file(
            session,
            bronze_dir,
            SOURCE,
            remote.name,
            client.download(remote),
            BronzeChannel.HTTP_FETCH,
            now,
            source_url=remote.url,
        )
        if document is None:
            logger.info("Same content already in bronze: %s", remote.name)
            continue
        landed.append(document)
        logger.info("Landed %s", document.relative_path)
    return landed


def fetch(
    session: Session,
    bronze_dir: Path,
    now: datetime,
    statement_date: date | None = None,
) -> list[BronzeDocument]:
    """Log in with the configured credentials and land the new documents."""
    if not settings.INTER_GESTION_EMAIL or not settings.INTER_GESTION_PASSWORD:
        raise MissingCredentialsError(
            "INTER_GESTION_EMAIL and INTER_GESTION_PASSWORD must be set"
        )
    with httpx.Client(follow_redirects=True, timeout=30) as http:
        sync_bronze_index(session, bronze_dir, now)
        client = InterGestionClient(http)
        client.login(
            settings.INTER_GESTION_EMAIL,
            settings.INTER_GESTION_PASSWORD.get_secret_value(),
        )
        return fetch_bronze(
            client, session, bronze_dir, statement_date or date.today(), now
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    # httpx logs full URLs at INFO, including the SSO callback token
    logging.getLogger("httpx").setLevel(logging.WARNING)
    statement_date = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        try:
            fetch(session, settings.bronze_dir, datetime.now(UTC), statement_date)
        except MissingCredentialsError as error:
            sys.exit(str(error))


if __name__ == "__main__":
    main()

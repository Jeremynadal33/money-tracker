"""Bronze layer: fetch raw Inter Gestion pages and statements into a new run directory.

Usage: uv run python -m money_tracker_backend.sources.inter_gestion.bronze [YYYY-MM-DD]
Credentials come from INTER_GESTION_EMAIL and INTER_GESTION_PASSWORD.
"""

import hashlib
import json
import logging
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from money_tracker_backend.core.config import settings
from money_tracker_backend.sources.inter_gestion.client import InterGestionClient
from money_tracker_backend.sources.inter_gestion.silver import METADATA_SUFFIX, SOURCE
from money_tracker_backend.sources.inter_gestion.subscriptions import (
    parse_subscriptions_page,
)

logger = logging.getLogger(__name__)


def fetch_bronze(
    client: InterGestionClient,
    bronze_dir: Path,
    statement_date: date,
    now: datetime,
) -> list[Path]:
    """Save the subscriptions page and any statement not yet in bronze.

    Returns the paths of the newly saved statements.
    """
    source_dir = bronze_dir / SOURCE
    run_dir = source_dir / now.strftime("%Y-%m-%dT%H%M%SZ")
    run_dir.mkdir(parents=True)
    known = {path.name for path in source_dir.glob("**/*.pdf")}

    page = client.subscriptions_page()
    _write(run_dir / "souscriptions.html", page.encode(), url=None, now=now)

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

    saved = []
    for subscription in client.list_subscriptions(page):
        document = client.find_or_generate_statement(subscription, statement_date)
        if document.name in known:
            logger.info("Already in bronze: %s", document.name)
            continue
        path = run_dir / document.name
        _write(path, client.download(document), url=document.url, now=now)
        saved.append(path)
        logger.info("Saved %s", path.relative_to(bronze_dir))
    return saved


def _write(path: Path, content: bytes, url: str | None, now: datetime) -> None:
    path.write_bytes(content)
    metadata = {
        "url": url,
        "fetched_at": now.isoformat(),
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    path.with_name(path.name + METADATA_SUFFIX).write_text(
        json.dumps(metadata, indent=2)
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    # httpx logs full URLs at INFO, including the SSO callback token
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if not settings.INTER_GESTION_EMAIL or not settings.INTER_GESTION_PASSWORD:
        sys.exit("INTER_GESTION_EMAIL and INTER_GESTION_PASSWORD must be set")
    statement_date = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None
    with httpx.Client(follow_redirects=True, timeout=30) as http:
        client = InterGestionClient(http)
        client.login(
            settings.INTER_GESTION_EMAIL,
            settings.INTER_GESTION_PASSWORD.get_secret_value(),
        )
        fetch_bronze(
            client,
            settings.bronze_dir,
            statement_date or date.today(),
            datetime.now(UTC),
        )


if __name__ == "__main__":
    main()

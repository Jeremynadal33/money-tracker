"""Silver layer: parse Inter Gestion bronze files into cleaned, deduplicated tables.

Usage: uv run python -m money_tracker_backend.sources.inter_gestion.silver
"""

import hashlib
import json
import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlmodel import Session, select

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import (
    BronzeDocument,
    SilverInterGestionDividend,
    SilverInterGestionPayment,
    SilverInterGestionStatement,
    SilverInterGestionSubscription,
)
from money_tracker_backend.models.technical import utc_now
from money_tracker_backend.sources.inter_gestion.statement import (
    Statement,
    StatementLine,
    parse_statement_pdf,
)
from money_tracker_backend.sources.inter_gestion.subscriptions import (
    parse_subscriptions_page,
)

SOURCE = "inter_gestion"
STATEMENT_GLOB = "**/Releve_Situation_*.pdf"
SUBSCRIPTIONS_PAGE_GLOB = "**/souscriptions.html"
METADATA_SUFFIX = ".meta.json"

logger = logging.getLogger(__name__)


def load_silver(
    session: Session,
    bronze_dir: Path,
    parse_statement: Callable[[Path], Statement] = parse_statement_pdf,
    now: Callable[[], datetime] = utc_now,
) -> int:
    """Return the number of bronze files newly loaded into silver."""
    ingested_at = now()

    def load_page(document: BronzeDocument, path: Path) -> None:
        load_silver_subscriptions_page(session, document, path, ingested_at)

    def load_pdf(document: BronzeDocument, path: Path) -> None:
        load_silver_statement(session, document, parse_statement(path), ingested_at)

    source_dir = bronze_dir / SOURCE
    loaded = 0
    for pattern, load in (
        (SUBSCRIPTIONS_PAGE_GLOB, load_page),
        (STATEMENT_GLOB, load_pdf),
    ):
        for path in sorted(source_dir.glob(pattern)):
            sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            if session.exec(
                select(BronzeDocument).where(BronzeDocument.sha256 == sha256)
            ).first():
                continue
            document = BronzeDocument(
                source=SOURCE,
                relative_path=path.relative_to(bronze_dir).as_posix(),
                sha256=sha256,
                ingested_at=ingested_at,
            )
            session.add(document)
            session.flush()
            load(document, path)
            session.commit()
            loaded += 1
            logger.info("Loaded %s", document.relative_path)
    return loaded


def load_silver_subscriptions_page(
    session: Session, document: BronzeDocument, path: Path, ingested_at: datetime
) -> list[SilverInterGestionSubscription]:
    metadata_path = path.with_name(path.name + METADATA_SUFFIX)
    captured_at = datetime.fromisoformat(
        json.loads(metadata_path.read_text())["fetched_at"]
    )
    rows = [
        SilverInterGestionSubscription(
            bronze_document_id=document.id,
            captured_at=captured_at,
            subscription_number=line.subscription_number,
            category=line.category,
            product=line.product,
            holding=line.holding,
            scheduled_savings=line.scheduled_savings,
            invested_cents=line.invested_cents,
            shares=line.shares,
            subscription_date=line.subscription_date,
            enjoyment_date=line.enjoyment_date,
            has_statement=line.has_statement,
            ingested_at=ingested_at,
        )
        for line in parse_subscriptions_page(path.read_text())
    ]
    session.add_all(rows)
    return rows


def load_silver_statement(
    session: Session,
    document: BronzeDocument,
    statement: Statement,
    ingested_at: datetime,
) -> SilverInterGestionStatement:
    row = SilverInterGestionStatement(
        bronze_document_id=document.id,
        statement_date=statement.statement_date,
        subscription_number=statement.subscription_number,
        product=statement.product,
        shares=statement.shares,
        holding=statement.holding,
        subscription_date=statement.subscription_date,
        enjoyment_date=statement.enjoyment_date,
        withdrawal_value_cents=statement.withdrawal_value_cents,
        initial_subscription_cents=statement.initial_subscription_cents,
        cumulative_payments_cents=statement.cumulative_payments_cents,
        total_withdrawals_cents=statement.total_withdrawals_cents,
        ingested_at=ingested_at,
    )
    session.add(row)
    session.flush()
    _add_new_lines(session, SilverInterGestionDividend, row, statement.dividends)
    _add_new_lines(session, SilverInterGestionPayment, row, statement.payments)
    return row


def _add_new_lines(
    session: Session,
    model: type[SilverInterGestionDividend] | type[SilverInterGestionPayment],
    statement_row: SilverInterGestionStatement,
    lines: list[StatementLine],
) -> None:
    for line in lines:
        existing = session.exec(
            select(model).where(
                model.subscription_number == statement_row.subscription_number,
                model.paid_on == line.paid_on,
                model.label == line.label,
                model.amount_cents == line.amount_cents,
            )
        ).first()
        if existing:
            continue
        session.add(
            model(
                first_seen_statement_id=statement_row.id,
                subscription_number=statement_row.subscription_number,
                paid_on=line.paid_on,
                label=line.label,
                amount_cents=line.amount_cents,
                ingested_at=statement_row.ingested_at,
            )
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine = get_engine()
    init_db(engine)
    with Session(engine) as session:
        loaded = load_silver(session, settings.bronze_dir)
    logger.info("%d new bronze file(s) loaded", loaded)


if __name__ == "__main__":
    main()

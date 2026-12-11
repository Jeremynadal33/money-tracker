"""Silver layer: parse Inter Gestion bronze files into cleaned, deduplicated tables.

Usage: uv run python -m money_tracker_backend.sources.inter_gestion.silver
"""

import logging
import re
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
from money_tracker_backend.sources.bronze_store import sync_bronze_index
from money_tracker_backend.sources.inter_gestion.statement import (
    Statement,
    StatementLine,
    parse_statement_pdf,
)
from money_tracker_backend.sources.inter_gestion.subscriptions import (
    parse_subscriptions_page,
)
from money_tracker_backend.sources.silver_loads import (
    SkippedDocumentError,
    load_pending,
)

SOURCE = "inter_gestion"
SUBSCRIPTIONS_PAGE = "souscriptions.html"
STATEMENT_RE = re.compile(r"^Releve_Situation_.+\.pdf$")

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
        if document.original_filename == SUBSCRIPTIONS_PAGE:
            load_silver_subscriptions_page(session, document, path, ingested_at)
        elif STATEMENT_RE.match(document.original_filename):
            load_silver_statement(session, document, parse_statement(path), ingested_at)
        else:
            raise SkippedDocumentError("Not an Inter Gestion statement or page")

    return load_pending(session, bronze_dir, SOURCE, load, ingested_at)


def load_silver_subscriptions_page(
    session: Session, document: BronzeDocument, path: Path, ingested_at: datetime
) -> list[SilverInterGestionSubscription]:
    rows = [
        SilverInterGestionSubscription(
            bronze_document_id=document.id,
            captured_at=document.landed_at,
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
    duplicate = session.exec(
        select(SilverInterGestionStatement).where(
            SilverInterGestionStatement.subscription_number
            == statement.subscription_number,
            SilverInterGestionStatement.statement_date == statement.statement_date,
        )
    ).first()
    if duplicate:
        raise SkippedDocumentError(
            f"Same statement as bronze document {duplicate.bronze_document_id}"
        )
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
    logger.info("%d new bronze document(s) loaded", loaded)


if __name__ == "__main__":
    main()

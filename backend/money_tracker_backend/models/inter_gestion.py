from datetime import date, datetime
from decimal import Decimal

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.technical import utc_now


class SilverInterGestionSubscription(SQLModel, table=True):
    """One product line of the "Souscriptions" page, per captured page."""

    __tablename__ = "silver_inter_gestion_subscription"
    __table_args__ = (UniqueConstraint("bronze_document_id", "subscription_number"),)

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id")
    captured_at: datetime
    subscription_number: str = Field(index=True)
    category: str | None
    product: str
    holding: str
    scheduled_savings: str
    invested_cents: int
    shares: Decimal = Field(max_digits=18, decimal_places=6)
    subscription_date: date
    enjoyment_date: date | None
    has_statement: bool
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverInterGestionStatement(SQLModel, table=True):
    __tablename__ = "silver_inter_gestion_statement"
    __table_args__ = (UniqueConstraint("subscription_number", "statement_date"),)

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id", unique=True)
    statement_date: date
    subscription_number: str = Field(index=True)
    product: str
    shares: Decimal = Field(max_digits=18, decimal_places=6)
    holding: str
    subscription_date: date
    enjoyment_date: date
    withdrawal_value_cents: int
    initial_subscription_cents: int
    cumulative_payments_cents: int
    total_withdrawals_cents: int | None
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverInterGestionDividend(SQLModel, table=True):
    """Statements only list the latest rows, so rows are deduplicated across them."""

    __tablename__ = "silver_inter_gestion_dividend"
    __table_args__ = (
        UniqueConstraint("subscription_number", "paid_on", "label", "amount_cents"),
    )

    id: int | None = Field(default=None, primary_key=True)
    first_seen_statement_id: int = Field(
        foreign_key="silver_inter_gestion_statement.id"
    )
    subscription_number: str = Field(index=True)
    paid_on: date
    label: str
    amount_cents: int
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverInterGestionPayment(SQLModel, table=True):
    """Statements only list the latest rows, so rows are deduplicated across them."""

    __tablename__ = "silver_inter_gestion_payment"
    __table_args__ = (
        UniqueConstraint("subscription_number", "paid_on", "label", "amount_cents"),
    )

    id: int | None = Field(default=None, primary_key=True)
    first_seen_statement_id: int = Field(
        foreign_key="silver_inter_gestion_statement.id"
    )
    subscription_number: str = Field(index=True)
    paid_on: date
    label: str
    amount_cents: int
    ingested_at: datetime = Field(default_factory=utc_now)

from datetime import date, datetime
from decimal import Decimal

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.technical import utc_now


class SilverAbeilleStatement(SQLModel, table=True):
    __tablename__ = "silver_abeille_statement"
    __table_args__ = (UniqueConstraint("contract_number", "statement_date"),)

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id", unique=True)
    statement_date: date
    contract_name: str
    contract_number: str = Field(index=True)
    product_type: str
    effective_date: date
    surrender_value_cents: int
    net_premiums_cents: int
    unrealized_gain_cents: int
    advances_cents: int
    pending_payment_cents: int | None
    pending_payment_date: date | None
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverAbeillePosition(SQLModel, table=True):
    __tablename__ = "silver_abeille_position"

    id: int | None = Field(default=None, primary_key=True)
    statement_id: int = Field(foreign_key="silver_abeille_statement.id", index=True)
    management_mode: str
    support: str
    valuation_date: date
    value_cents: int
    units: Decimal = Field(max_digits=18, decimal_places=6)
    unit_value: Decimal = Field(max_digits=18, decimal_places=6)
    ingested_at: datetime = Field(default_factory=utc_now)

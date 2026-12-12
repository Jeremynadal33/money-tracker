from datetime import date, datetime

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.technical import utc_now


class SilverCreditAgricoleBalance(SQLModel, table=True):
    """Balance of one contract in a saved account summary."""

    __tablename__ = "silver_credit_agricole_balance"
    __table_args__ = (
        UniqueConstraint("bronze_document_id", "account_number", "product_code"),
    )

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id", index=True)
    captured_at: datetime
    family: str
    product_code: str
    product: str
    label: str
    account_number: str = Field(index=True)
    currency: str
    balance_cents: int
    valued_on: date | None
    ingested_at: datetime = Field(default_factory=utc_now)

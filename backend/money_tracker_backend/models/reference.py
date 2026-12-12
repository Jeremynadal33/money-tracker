from datetime import date, datetime
from decimal import Decimal

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.technical import utc_now


class ReferenceSavingsRate(SQLModel, table=True):
    """Gross yearly rate of a savings product, maintained by hand in the repo."""

    __tablename__ = "reference_savings_rate"
    __table_args__ = (UniqueConstraint("product", "effective_from"),)

    id: int | None = Field(default=None, primary_key=True)
    product: str = Field(index=True)
    effective_from: date
    rate_percent: Decimal = Field(max_digits=6, decimal_places=3)
    source: str
    ingested_at: datetime = Field(default_factory=utc_now)

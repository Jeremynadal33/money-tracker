from datetime import date, datetime
from decimal import Decimal

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.technical import utc_now


class SilverMonPetitPlacementAccount(SQLModel, table=True):
    """State of one investment account at its last valuation."""

    __tablename__ = "silver_mon_petit_placement_account"
    __table_args__ = (UniqueConstraint("account_id", "valued_on"),)

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id", unique=True)
    account_id: str = Field(index=True)
    account_reference: str
    provider: str
    contract_type: str
    management_mode: str
    status: str
    effective_date: date
    valued_on: date
    value_cents: int
    invested_cents: int
    repurchased_cents: int
    gain_cents: int
    performance_percent: Decimal = Field(max_digits=12, decimal_places=4)
    annualized_performance_percent: Decimal = Field(max_digits=12, decimal_places=4)
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverMonPetitPlacementPosition(SQLModel, table=True):
    __tablename__ = "silver_mon_petit_placement_position"

    id: int | None = Field(default=None, primary_key=True)
    account_snapshot_id: int = Field(
        foreign_key="silver_mon_petit_placement_account.id", index=True
    )
    product_name: str
    product_slug: str
    compartment: str
    valued_on: date
    value_cents: int
    invested_cents: int
    repurchased_cents: int
    units: Decimal | None = Field(max_digits=18, decimal_places=6)
    average_acquisition_price: Decimal | None = Field(max_digits=18, decimal_places=6)
    performance_percent: Decimal = Field(max_digits=12, decimal_places=4)
    ingested_at: datetime = Field(default_factory=utc_now)

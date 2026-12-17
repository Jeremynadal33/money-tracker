from datetime import date, datetime
from decimal import Decimal

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.technical import utc_now


class SilverAlderanAttestation(SQLModel, table=True):
    __tablename__ = "silver_alderan_attestation"
    __table_args__ = (UniqueConstraint("investor_number", "attested_on"),)

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id", unique=True)
    investor_number: str = Field(index=True)
    attested_on: date
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverAlderanHolding(SQLModel, table=True):
    __tablename__ = "silver_alderan_holding"

    id: int | None = Field(default=None, primary_key=True)
    attestation_id: int = Field(foreign_key="silver_alderan_attestation.id", index=True)
    fund: str
    investment_type: str
    shares: Decimal = Field(max_digits=18, decimal_places=6)
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverAlderanOperation(SQLModel, table=True):
    __tablename__ = "silver_alderan_operation"

    id: int | None = Field(default=None, primary_key=True)
    attestation_id: int = Field(foreign_key="silver_alderan_attestation.id", index=True)
    fund: str
    investment_type: str
    nature: str
    shares: Decimal = Field(max_digits=18, decimal_places=6)
    transaction_date: date
    enjoyment_date: date | None
    is_co_subscription: bool
    ingested_at: datetime = Field(default_factory=utc_now)

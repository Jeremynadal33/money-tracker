from datetime import date, datetime
from decimal import Decimal

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.gold import FlowKind
from money_tracker_backend.models.technical import utc_now


class SilverArkeaReimSnapshot(SQLModel, table=True):
    __tablename__ = "silver_arkea_reim_snapshot"
    __table_args__ = (UniqueConstraint("valued_on"),)

    id: int | None = Field(default=None, primary_key=True)
    bronze_document_id: int = Field(foreign_key="bronze_document.id", unique=True)
    valued_on: date
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverArkeaReimHolding(SQLModel, table=True):
    __tablename__ = "silver_arkea_reim_holding"

    id: int | None = Field(default=None, primary_key=True)
    snapshot_id: int = Field(foreign_key="silver_arkea_reim_snapshot.id", index=True)
    product_id: int
    product_code: str
    product_name: str
    property_nature: str
    units: Decimal = Field(max_digits=18, decimal_places=6)
    unit_value: Decimal = Field(max_digits=18, decimal_places=6)
    value_cents: int
    ingested_at: datetime = Field(default_factory=utc_now)


class SilverArkeaReimOperation(SQLModel, table=True):
    __tablename__ = "silver_arkea_reim_operation"

    id: int | None = Field(default=None, primary_key=True)
    snapshot_id: int = Field(foreign_key="silver_arkea_reim_snapshot.id", index=True)
    product_id: int
    product_name: str
    operation_date: date
    label: str
    kind: FlowKind
    amount_cents: int
    ingested_at: datetime = Field(default_factory=utc_now)

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlmodel import Field, SQLModel, UniqueConstraint

from money_tracker_backend.models.technical import utc_now


class AssetClass(StrEnum):
    EQUITIES = "equities"
    BONDS = "bonds"
    EURO_FUND = "euro_fund"
    GOLD = "gold"
    DIVERSIFIED = "diversified"
    STRUCTURED = "structured"
    REAL_ESTATE = "real_estate"
    SAVINGS_ACCOUNT = "savings_account"
    CASH = "cash"
    UNCLASSIFIED = "unclassified"


class DatedPeriod(SQLModel):
    """Validity of a reference row, both bounds included.

    Without effective_to, the row holds until the next row of the same key starts.
    """

    effective_from: date
    effective_to: date | None = None


class ReferenceSavingsRate(DatedPeriod, table=True):
    """Gross yearly rate of a savings product, maintained by hand."""

    __tablename__ = "reference_savings_rate"
    __table_args__ = (UniqueConstraint("product", "effective_from"),)

    id: int | None = Field(default=None, primary_key=True)
    product: str = Field(index=True)
    rate_percent: Decimal = Field(max_digits=6, decimal_places=3)
    source: str
    ingested_at: datetime = Field(default_factory=utc_now)


class ReferenceAssetClass(DatedPeriod, table=True):
    """Asset class of a support, keyed by the support name the source gives."""

    __tablename__ = "reference_asset_class"
    __table_args__ = (UniqueConstraint("support", "effective_from"),)

    id: int | None = Field(default=None, primary_key=True)
    support: str = Field(index=True)
    asset_class: AssetClass
    ingested_at: datetime = Field(default_factory=utc_now)


class ReferenceScpiPrice(DatedPeriod, table=True):
    """Price of one SCPI share, as published by the management company."""

    __tablename__ = "reference_scpi_price"
    __table_args__ = (UniqueConstraint("product", "effective_from"),)

    id: int | None = Field(default=None, primary_key=True)
    product: str = Field(index=True)
    subscription_price: Decimal = Field(max_digits=12, decimal_places=2)
    # Only needed for subscriptions without statement, which give no withdrawal value
    withdrawal_price: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    source: str
    ingested_at: datetime = Field(default_factory=utc_now)


class ReferenceLoan(DatedPeriod, table=True):
    """Amortizing loan entered by hand; effective_from is the day the funds were released.

    The first installment falls one month later. The last one is not stored: it
    absorbs the rounding so that the balance ends at zero.
    """

    __tablename__ = "reference_loan"
    __table_args__ = (UniqueConstraint("loan_key", "effective_from"),)

    id: int | None = Field(default=None, primary_key=True)
    loan_key: str = Field(index=True)
    label: str
    lender: str
    principal_cents: int
    annual_rate_percent: Decimal = Field(max_digits=6, decimal_places=3)
    term_months: int = Field(ge=1)
    monthly_payment_cents: int
    # Premium paid on top of the installment; it does not reduce the balance
    insurance_monthly_cents: int = 0
    ingested_at: datetime = Field(default_factory=utc_now)


class Owner(SQLModel, table=True):
    """Holder of contracts. Contracts without ownership belong to the default owner."""

    __tablename__ = "owner"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    is_default: bool = False


class ContractOwnership(DatedPeriod, table=True):
    __tablename__ = "contract_ownership"
    __table_args__ = (UniqueConstraint("contract_key", "owner_id", "effective_from"),)

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str = Field(index=True)
    owner_id: int = Field(foreign_key="owner.id")
    share_percent: Decimal = Field(max_digits=6, decimal_places=2)


class ReferenceScheduledPayment(DatedPeriod, table=True):
    """Recurring monthly payment into a contract, for sources that do not list them."""

    __tablename__ = "reference_scheduled_payment"
    __table_args__ = (UniqueConstraint("contract_key", "effective_from"),)

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str = Field(index=True)
    amount_cents: int
    day_of_month: int = Field(ge=1, le=28)


class ReferenceScheduledAllocation(SQLModel, table=True):
    """Share of a scheduled payment invested in one support.

    A payment without allocation is split like the contract's current holdings.
    """

    __tablename__ = "reference_scheduled_allocation"
    __table_args__ = (UniqueConstraint("payment_id", "support"),)

    id: int | None = Field(default=None, primary_key=True)
    payment_id: int = Field(foreign_key="reference_scheduled_payment.id", index=True)
    support: str
    percent: Decimal = Field(max_digits=6, decimal_places=2)

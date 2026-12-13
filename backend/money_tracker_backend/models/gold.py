"""Gold layer: every source merged into one model, rebuilt from scratch each time."""

from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlmodel import Field, SQLModel

from money_tracker_backend.models.reference import AssetClass


class Envelope(StrEnum):
    LIFE_INSURANCE = "life_insurance"
    PEA = "pea"
    CTO = "cto"
    SAVINGS_ACCOUNT = "savings_account"
    SCPI = "scpi"
    CURRENT_ACCOUNT = "current_account"


class FlowKind(StrEnum):
    PAYMENT = "payment"
    WITHDRAWAL = "withdrawal"
    DIVIDEND = "dividend"
    REINVESTED_DIVIDEND = "reinvested_dividend"


class FlowPrecision(StrEnum):
    EXACT = "exact"
    SCHEDULED = "scheduled"
    INFERRED = "inferred"


class Valuation(StrEnum):
    """How SCPI shares are valued; other contracts have a single value."""

    WITHDRAWAL = "withdrawal"
    PURCHASE = "purchase"


class ReturnMethod(StrEnum):
    XIRR = "xirr"
    XIRR_ESTIMATED = "xirr_estimated"
    APPROX = "approx"
    DISTRIBUTION = "distribution"
    PROVIDER = "provider"
    REFERENCE_RATE = "reference_rate"
    UNKNOWN = "unknown"
    EXCLUDED = "excluded"


class GoldContract(SQLModel, table=True):
    __tablename__ = "gold_contract"

    key: str = Field(primary_key=True)
    source: str = Field(index=True)
    provider: str
    envelope: Envelope
    label: str
    insurer: str | None = None
    opened_on: date | None = None
    valued_on: date


class GoldContractSnapshot(SQLModel, table=True):
    """State of a contract on a valuation date of its source."""

    __tablename__ = "gold_contract_snapshot"

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str = Field(foreign_key="gold_contract.key", index=True)
    valued_on: date
    value_cents: int
    purchase_value_cents: int
    invested_cents: int | None


class GoldHolding(SQLModel, table=True):
    """One support of a contract snapshot."""

    __tablename__ = "gold_holding"

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str = Field(foreign_key="gold_contract.key", index=True)
    valued_on: date
    support: str
    asset_class: AssetClass
    value_cents: int
    purchase_value_cents: int
    invested_cents: int | None


class GoldCashFlow(SQLModel, table=True):
    """Money moved into (payment) or out of (withdrawal, dividend) a contract.

    Amounts are positive; the kind gives the direction.
    """

    __tablename__ = "gold_cash_flow"

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str = Field(foreign_key="gold_contract.key", index=True)
    flow_date: date
    support: str
    asset_class: AssetClass
    amount_cents: int
    kind: FlowKind
    precision: FlowPrecision
    label: str | None = None


class GoldContractReturn(SQLModel, table=True):
    __tablename__ = "gold_contract_return"

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str = Field(foreign_key="gold_contract.key", index=True)
    valuation: Valuation
    annual_rate_percent: Decimal | None = Field(max_digits=12, decimal_places=4)
    method: ReturnMethod


class GoldDailyValue(SQLModel, table=True):
    """Value of a contract every day, carrying its last snapshot forward."""

    __tablename__ = "gold_daily_value"

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str = Field(foreign_key="gold_contract.key", index=True)
    day: date = Field(index=True)
    value_cents: int
    purchase_value_cents: int
    invested_cents: int | None


class GoldIssue(SQLModel, table=True):
    """Something the admin should look at, found while building gold."""

    __tablename__ = "gold_issue"

    id: int | None = Field(default=None, primary_key=True)
    contract_key: str | None = None
    kind: str
    message: str

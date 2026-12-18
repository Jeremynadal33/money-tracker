from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from money_tracker_backend.loans import PrepaymentMode
from money_tracker_backend.models import (
    AssetClass,
    Envelope,
    FlowKind,
    FlowPrecision,
    ReturnMethod,
    RunStatus,
    RunTrigger,
)


class GroupOut(BaseModel):
    key: str
    value_cents: int
    share_percent: Decimal
    rate_percent: Decimal | None
    coverage_percent: Decimal | None


class FreshnessOut(BaseModel):
    source: str
    label: str
    valued_on: date | None
    age_days: int | None
    max_age_days: int
    stale: bool


class SummaryOut(BaseModel):
    valued_on: date | None
    total_cents: int
    liabilities_cents: int
    net_cents: int
    invested_cents: int
    gain_cents: int
    rate_percent: Decimal | None
    coverage_percent: Decimal | None
    by_asset_class: list[GroupOut]
    by_provider: list[GroupOut]
    by_envelope: list[GroupOut]
    freshness: list[FreshnessOut]


class HistoryPointOut(BaseModel):
    day: date
    value_cents: int
    invested_cents: int
    liabilities_cents: int
    net_cents: int
    groups: dict[str, int]


class ContributionOut(BaseModel):
    period: str
    total_cents: int
    estimated_cents: int
    groups: dict[str, int]


class ContractOut(BaseModel):
    key: str
    source: str
    provider: str
    envelope: Envelope
    label: str
    insurer: str | None
    opened_on: date | None
    valued_on: date
    share_percent: Decimal
    value_cents: int
    invested_cents: int | None
    gain_cents: int | None
    rate_percent: Decimal | None
    method: ReturnMethod


class HoldingOut(BaseModel):
    support: str
    asset_class: AssetClass
    value_cents: int
    invested_cents: int | None
    gain_cents: int | None


class FlowOut(BaseModel):
    flow_date: date
    support: str
    asset_class: AssetClass
    amount_cents: int
    kind: FlowKind
    precision: FlowPrecision
    label: str | None


class SnapshotOut(BaseModel):
    valued_on: date
    value_cents: int
    invested_cents: int | None


class ContractDetailOut(ContractOut):
    holdings: list[HoldingOut]
    flows: list[FlowOut]
    snapshots: list[SnapshotOut]


class RunOut(BaseModel):
    id: int
    source: str
    trigger: RunTrigger
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    detail: str | None


class SourceOut(BaseModel):
    name: str
    label: str
    mode: str
    procedure: list[str]
    max_age_days: int
    valued_on: date | None
    age_days: int | None
    stale: bool
    last_landed_at: datetime | None
    last_run: RunOut | None


class IssueOut(BaseModel):
    contract_key: str | None
    kind: str
    message: str


class SupportOut(BaseModel):
    support: str
    asset_class: AssetClass
    value_cents: int


class PasteIn(BaseModel):
    text: str


class OwnerOut(BaseModel):
    id: int
    name: str
    is_default: bool


class OwnerIn(BaseModel):
    name: str


class ShareIn(BaseModel):
    owner_id: int
    share_percent: Decimal = Field(gt=0, le=100, max_digits=6, decimal_places=2)


class OwnershipIn(BaseModel):
    """One period of a contract with all its owners; the shares total 100 %."""

    contract_key: str
    effective_from: date
    effective_to: date | None = None
    shares: list[ShareIn] = Field(min_length=1)


class OwnershipOut(OwnershipIn):
    id: int


class NextInstallmentOut(BaseModel):
    number: int
    due_on: date
    payment_cents: int
    insurance_cents: int


class LoanOut(BaseModel):
    key: str
    label: str
    lender: str
    funded_on: date
    end_on: date
    principal_cents: int
    annual_rate_percent: Decimal
    term_months: int
    monthly_payment_cents: int
    insurance_monthly_cents: int
    share_percent: Decimal
    outstanding_cents: int
    repaid_percent: Decimal
    remaining_interest_cents: int
    total_interest_cents: int
    payments_made: int
    next_installment: NextInstallmentOut | None


class InstallmentOut(BaseModel):
    number: int
    due_on: date
    payment_cents: int
    interest_cents: int
    principal_cents: int
    insurance_cents: int
    balance_cents: int


class PrepaymentIn(BaseModel):
    on: date
    amount_cents: int = Field(gt=0)
    mode: PrepaymentMode


class SimulationIn(BaseModel):
    prepayments: list[PrepaymentIn] = Field(min_length=1, max_length=20)


class AppliedPrepaymentOut(BaseModel):
    on: date
    amount_cents: int
    mode: PrepaymentMode
    balance_before_cents: int
    balance_after_cents: int
    monthly_payment_cents: int
    remaining_months: int
    penalty_cents: int


class SimulationOut(BaseModel):
    applied: list[AppliedPrepaymentOut]
    original_end_on: date
    new_end_on: date | None
    months_saved: int
    interest_saved_cents: int
    penalty_cents: int
    net_saving_cents: int

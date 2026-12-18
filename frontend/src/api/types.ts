export type Valuation = "withdrawal" | "purchase";

export type Group = {
    key: string;
    value_cents: number;
    share_percent: string;
    rate_percent: string | null;
    coverage_percent: string | null;
};

export type Freshness = {
    source: string;
    label: string;
    valued_on: string | null;
    age_days: number | null;
    max_age_days: number;
    stale: boolean;
};

export type Summary = {
    valued_on: string | null;
    total_cents: number;
    liabilities_cents: number;
    net_cents: number;
    invested_cents: number;
    gain_cents: number;
    rate_percent: string | null;
    coverage_percent: string | null;
    by_asset_class: Group[];
    by_provider: Group[];
    by_envelope: Group[];
    freshness: Freshness[];
};

export type HistoryPoint = {
    day: string;
    value_cents: number;
    invested_cents: number;
    liabilities_cents: number;
    net_cents: number;
    groups: Record<string, number>;
};

export type Contribution = {
    period: string;
    total_cents: number;
    estimated_cents: number;
    groups: Record<string, number>;
};

export type Contract = {
    key: string;
    source: string;
    provider: string;
    envelope: string;
    label: string;
    insurer: string | null;
    opened_on: string | null;
    valued_on: string;
    share_percent: string;
    value_cents: number;
    invested_cents: number | null;
    gain_cents: number | null;
    rate_percent: string | null;
    method: string;
};

export type Holding = {
    support: string;
    asset_class: string;
    value_cents: number;
    invested_cents: number | null;
    gain_cents: number | null;
};

export type Flow = {
    flow_date: string;
    support: string;
    asset_class: string;
    amount_cents: number;
    kind: string;
    precision: string;
    label: string | null;
};

export type ContractDetail = Contract & {
    holdings: Holding[];
    flows: Flow[];
    snapshots: { valued_on: string; value_cents: number; invested_cents: number | null }[];
};

export type Run = {
    id: number;
    source: string;
    trigger: string;
    status: "running" | "success" | "failed";
    started_at: string;
    finished_at: string | null;
    detail: string | null;
};

export type Source = {
    name: string;
    label: string;
    mode: "fetch" | "upload" | "paste";
    procedure: string[];
    max_age_days: number;
    valued_on: string | null;
    age_days: number | null;
    stale: boolean;
    last_landed_at: string | null;
    last_run: Run | null;
};

export type Issue = { contract_key: string | null; kind: string; message: string };
export type Support = { support: string; asset_class: string; value_cents: number };
export type Owner = { id: number; name: string; is_default: boolean };
export type ReferenceRow = Record<string, unknown> & { id: number };
export type Share = { owner_id: number; share_percent: string };
export type OwnershipPayload = { contract_key: string; effective_from: string; effective_to: string | null; shares: Share[] };
export type Ownership = OwnershipPayload & { id: number };

export type NextInstallment = {
    number: number;
    due_on: string;
    payment_cents: number;
    insurance_cents: number;
};

export type Loan = {
    key: string;
    label: string;
    lender: string;
    funded_on: string;
    end_on: string;
    principal_cents: number;
    annual_rate_percent: string;
    term_months: number;
    monthly_payment_cents: number;
    insurance_monthly_cents: number;
    share_percent: string;
    outstanding_cents: number;
    repaid_percent: string;
    remaining_interest_cents: number;
    total_interest_cents: number;
    payments_made: number;
    next_installment: NextInstallment | null;
};

export type Installment = {
    number: number;
    due_on: string;
    payment_cents: number;
    interest_cents: number;
    principal_cents: number;
    insurance_cents: number;
    balance_cents: number;
};

export type PrepaymentMode = "duration" | "payment";

export type PrepaymentInput = { on: string; amount_cents: number; mode: PrepaymentMode };

export type AppliedPrepayment = PrepaymentInput & {
    balance_before_cents: number;
    balance_after_cents: number;
    monthly_payment_cents: number;
    remaining_months: number;
    penalty_cents: number;
};

export type Simulation = {
    applied: AppliedPrepayment[];
    original_end_on: string;
    new_end_on: string | null;
    months_saved: number;
    interest_saved_cents: number;
    penalty_cents: number;
    net_saving_cents: number;
};

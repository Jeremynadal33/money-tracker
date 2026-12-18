import { screen } from "@testing-library/react";
import { mockApi } from "@/test/mockApi";
import { renderPage } from "@/test/render";
import { NetWorthPage } from "./NetWorthPage";

const query = "?owner=household&valuation=withdrawal";

const SUMMARY = {
    valued_on: "2026-12-12",
    total_cents: 20_000_000,
    liabilities_cents: 5_000_000,
    net_cents: 15_000_000,
    invested_cents: 0,
    gain_cents: 0,
    rate_percent: null,
    coverage_percent: null,
    by_asset_class: [],
    by_provider: [],
    by_envelope: [],
    freshness: [],
};

const LOAN = {
    key: "scpi",
    label: "Crédit SCPI",
    lender: "Banque",
    funded_on: "2026-09-15",
    end_on: "2046-09-15",
    principal_cents: 5_100_000,
    annual_rate_percent: "4",
    term_months: 240,
    monthly_payment_cents: 60_598,
    insurance_monthly_cents: 0,
    share_percent: "100",
    outstanding_cents: 5_000_000,
    repaid_percent: "2",
    remaining_interest_cents: 4_000_000,
    total_interest_cents: 4_200_000,
    payments_made: 3,
    next_installment: { number: 4, due_on: "2027-01-15", payment_cents: 60_598, insurance_cents: 0 },
};

function mock(loans: unknown[]) {
    mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        [`GET /api/v1/portfolio/summary${query}`]: () => ({ status: 200, body: SUMMARY }),
        [`GET /api/v1/portfolio/history${query}`]: () => ({ status: 200, body: [] }),
        "GET /api/v1/portfolio/loans?owner=household": () => ({ status: 200, body: loans }),
    });
}

test("shows gross, loans, net and the leverage", async () => {
    mock([LOAN]);

    renderPage(<NetWorthPage />);

    expect(await screen.findByText("Patrimoine brut")).toBeInTheDocument();
    expect(screen.getByText(/200\s000\s€/)).toBeInTheDocument();
    expect(screen.getAllByText(/50\s000\s€/).length).toBeGreaterThan(0);
    expect(screen.getByText(/150\s000\s€/)).toBeInTheDocument();
    expect(screen.getByText(/25,0\s%/)).toBeInTheDocument();
    expect(screen.getByText("Crédit SCPI")).toBeInTheDocument();
});

test("says so when there is no loan", async () => {
    mock([]);

    renderPage(<NetWorthPage />);

    expect(await screen.findByText(/Aucun crédit/)).toBeInTheDocument();
});

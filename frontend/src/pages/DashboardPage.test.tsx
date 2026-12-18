import { screen } from "@testing-library/react";
import { mockApi } from "@/test/mockApi";
import { renderPage } from "@/test/render";
import { DashboardPage } from "./DashboardPage";

const group = (key: string, value: number) => ({
    key,
    value_cents: value,
    share_percent: "50",
    rate_percent: "3.5",
    coverage_percent: "100",
});

const SUMMARY = {
    valued_on: "2026-12-12",
    total_cents: 2_000_000,
    liabilities_cents: 0,
    net_cents: 2_000_000,
    invested_cents: 1_800_000,
    gain_cents: 200_000,
    rate_percent: "4.2",
    coverage_percent: "87.5",
    by_asset_class: [group("equities", 1_000_000), group("real_estate", 1_000_000)],
    by_provider: [group("Abeille", 2_000_000)],
    by_envelope: [group("life_insurance", 2_000_000)],
    freshness: [
        { source: "abeille", label: "Abeille", valued_on: "2026-10-01", age_days: 72, max_age_days: 35, stale: true },
    ],
};

const query = "?owner=household&valuation=withdrawal";

beforeEach(() => {
    mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        [`GET /api/v1/portfolio/summary${query}`]: () => ({ status: 200, body: SUMMARY }),
        [`GET /api/v1/portfolio/history${query}`]: () => ({ status: 200, body: [] }),
    });
});

test("shows the total, the return coverage and the breakdowns", async () => {
    renderPage(<DashboardPage />);

    expect(await screen.findByText("Patrimoine total")).toBeInTheDocument();
    expect(screen.getAllByText(/20\s000\s€/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Calculé sur 87,5 %/)).toBeInTheDocument();
    expect(screen.getByText("Actions")).toBeInTheDocument();
    expect(screen.getByText("SCPI")).toBeInTheDocument();
});

test("warns about stale sources", async () => {
    renderPage(<DashboardPage />);

    expect(await screen.findByRole("status")).toHaveTextContent("Abeille (72 j)");
});

test("shows gross and net worth when a loan is outstanding", async () => {
    mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        [`GET /api/v1/portfolio/summary${query}`]: () => ({
            status: 200,
            body: { ...SUMMARY, liabilities_cents: 500_000, net_cents: 1_500_000 },
        }),
        [`GET /api/v1/portfolio/history${query}`]: () => ({ status: 200, body: [] }),
    });

    renderPage(<DashboardPage />);

    expect(await screen.findByText("Patrimoine brut")).toBeInTheDocument();
    expect(screen.getByText("Patrimoine net")).toBeInTheDocument();
    expect(screen.getByText(/15\s000\s€/)).toBeInTheDocument();
});

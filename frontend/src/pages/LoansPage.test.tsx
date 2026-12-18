import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockApi } from "@/test/mockApi";
import { renderPage } from "@/test/render";
import { LoansPage } from "./LoansPage";

const LOAN = {
    key: "scpi",
    label: "Crédit SCPI",
    lender: "Banque",
    funded_on: "2026-09-15",
    end_on: "2046-09-15",
    principal_cents: 10_000_000,
    annual_rate_percent: "4",
    term_months: 240,
    monthly_payment_cents: 60_598,
    insurance_monthly_cents: 0,
    share_percent: "100",
    outstanding_cents: 9_900_000,
    repaid_percent: "0.6",
    remaining_interest_cents: 8_000_000,
    total_interest_cents: 8_465_000,
    payments_made: 3,
    next_installment: { number: 4, due_on: "2027-01-15", payment_cents: 60_598, insurance_cents: 0 },
};

const owner = "?owner=household";

test("shows the outstanding capital and the next installment", async () => {
    mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        [`GET /api/v1/portfolio/loans${owner}`]: () => ({ status: 200, body: [LOAN] }),
    });

    renderPage(<LoansPage />);

    expect(await screen.findByText("Crédit SCPI")).toBeInTheDocument();
    expect(screen.getAllByText(/99\s000\s€/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/605,98\s€/).length).toBeGreaterThan(0);
    expect(screen.getByText("3 / 240")).toBeInTheDocument();
});

test("loads the schedule on demand", async () => {
    const calls = mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        [`GET /api/v1/portfolio/loans${owner}`]: () => ({ status: 200, body: [LOAN] }),
        [`GET /api/v1/portfolio/loans/scpi/schedule${owner}`]: () => ({
            status: 200,
            body: [
                {
                    number: 1,
                    due_on: "2026-10-15",
                    payment_cents: 60_598,
                    interest_cents: 33_333,
                    principal_cents: 15_943,
                    insurance_cents: 0,
                    balance_cents: 10_142_457,
                },
            ],
        }),
    });
    renderPage(<LoansPage />);

    await userEvent.click(await screen.findByRole("button", { name: "Voir l'échéancier" }));

    expect(await screen.findByText(/333,33\s€/)).toBeInTheDocument();
    expect(calls.some((call) => call.url.includes("/schedule"))).toBe(true);
});

test("explains how to add a loan when there is none", async () => {
    mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        [`GET /api/v1/portfolio/loans${owner}`]: () => ({ status: 200, body: [] }),
    });

    renderPage(<LoansPage />);

    expect(await screen.findByText(/Aucun crédit/)).toBeInTheDocument();
});

test("simulates an early repayment against the SCPI return", async () => {
    const calls = mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        [`GET /api/v1/portfolio/loans${owner}`]: () => ({ status: 200, body: [LOAN] }),
        "GET /api/v1/portfolio/summary?owner=household&valuation=withdrawal": () => ({
            status: 200,
            body: {
                by_envelope: [{ key: "scpi", value_cents: 1, share_percent: "100", rate_percent: "4", coverage_percent: "100" }],
            },
        }),
        [`GET /api/v1/portfolio/loans/scpi/prepayment?amount_cents=2000000&on=${new Date().toISOString().slice(0, 10)}`]: () => ({
            status: 200,
            body: {
                amount_cents: 2_000_000,
                on: "2026-12-18",
                balance_before_cents: 9_900_000,
                balance_after_cents: 7_900_000,
                new_end_on: "2046-01-15",
                months_saved: 66,
                interest_saved_cents: 3_000_000,
                penalty_cents: 20_000,
                net_saving_cents: 2_980_000,
            },
        }),
    });
    renderPage(<LoansPage />);

    const amount = await screen.findByLabelText("Montant remboursé");
    await userEvent.clear(amount);
    await userEvent.type(amount, "20000");
    await userEvent.click(screen.getByRole("button", { name: "Simuler" }));

    expect(await screen.findByText("66 mois gagnés")).toBeInTheDocument();
    expect(screen.getByText(/29\s800\s€/)).toBeInTheDocument();
    expect(calls.length).toBeGreaterThan(0);
});

import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockApi } from "@/test/mockApi";
import { renderPage } from "@/test/render";
import { OwnershipForm } from "./OwnershipForm";

const OWNERS = [
    { id: 1, name: "Moi", is_default: true },
    { id: 2, name: "Autre", is_default: false },
];
const CONTRACTS = [{ key: "abeille:A1", provider: "Abeille", label: "Vie" }];

function routes(extra: Parameters<typeof mockApi>[0] = {}) {
    return mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        "GET /api/v1/admin/owners": () => ({ status: 200, body: OWNERS }),
        "GET /api/v1/contracts?owner=household&valuation=withdrawal": () => ({ status: 200, body: CONTRACTS }),
        ...extra,
    });
}

test("saves only once the shares total 100 %", async () => {
    const calls = routes({ "POST /api/v1/admin/ownerships": () => ({ status: 201, body: { id: 1 } }) });
    const onClose = vi.fn();
    renderPage(<OwnershipForm ownership={null} onSaved={vi.fn()} onClose={onClose} />);

    await screen.findByRole("option", { name: "Abeille · Vie" });
    await userEvent.selectOptions(screen.getByLabelText("Contrat"), "abeille:A1");
    await userEvent.type(screen.getByLabelText("Du"), "2024-01-01");
    await userEvent.clear(screen.getByLabelText("Part 1 (%)"));
    await userEvent.type(screen.getByLabelText("Part 1 (%)"), "60");
    await userEvent.click(screen.getByRole("button", { name: "Ajouter un titulaire" }));
    await userEvent.selectOptions(screen.getByLabelText("Titulaire 2"), "2");
    await userEvent.type(screen.getByLabelText("Part 2 (%)"), "30");

    expect(screen.getByText(/Total : 90 %/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enregistrer" })).toBeDisabled();

    await userEvent.clear(screen.getByLabelText("Part 2 (%)"));
    await userEvent.type(screen.getByLabelText("Part 2 (%)"), "40");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));

    const post = calls.find((call) => call.init?.method === "POST");
    expect(JSON.parse(String(post?.init?.body))).toEqual({
        contract_key: "abeille:A1",
        effective_from: "2024-01-01",
        effective_to: null,
        shares: [
            { owner_id: 1, share_percent: "60" },
            { owner_id: 2, share_percent: "40" },
        ],
    });
    expect(onClose).toHaveBeenCalled();
});

test("refuses the same owner twice", async () => {
    routes();
    renderPage(<OwnershipForm ownership={null} onSaved={vi.fn()} onClose={vi.fn()} />);

    await userEvent.click(await screen.findByRole("button", { name: "Ajouter un titulaire" }));
    await userEvent.selectOptions(screen.getByLabelText("Titulaire 2"), "1");

    expect(screen.getByRole("alert")).toHaveTextContent("qu'une fois");
    expect(screen.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
});

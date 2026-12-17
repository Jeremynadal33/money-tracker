import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockApi } from "@/test/mockApi";
import { renderPage } from "@/test/render";
import type { Source } from "@/api/types";
import { UpdateModal } from "./UpdateModal";

const SOURCE: Source = {
    name: "credit_agricole",
    label: "Crédit Agricole",
    mode: "paste",
    procedure: ["Ouvrir https://example.com/synthesis", "Coller le JSON ci-dessous."],
    max_age_days: 35,
    valued_on: null,
    age_days: null,
    stale: true,
    last_landed_at: null,
    last_run: null,
};

test("pastes the JSON and closes", async () => {
    const calls = mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        "POST /api/v1/admin/sources/credit_agricole/paste": () => ({ status: 202, body: { id: 1 } }),
    });
    const onClose = vi.fn();
    renderPage(<UpdateModal source={SOURCE} onClose={onClose} />);

    expect(screen.getByRole("link", { name: "https://example.com/synthesis" })).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("JSON de la synthèse"), "{{}");
    await userEvent.click(screen.getByRole("button", { name: "Importer" }));

    const paste = calls.find((call) => call.url.endsWith("/paste"));
    expect(JSON.parse(String(paste?.init?.body))).toEqual({ text: "{}" });
    expect(onClose).toHaveBeenCalled();
});

test("shows why the server refused the paste", async () => {
    mockApi({
        "GET /api/v1/auth/me": () => ({ status: 204 }),
        "POST /api/v1/admin/sources/credit_agricole/paste": () => ({
            status: 422,
            body: { detail: "JSON invalide : Expecting value" },
        }),
    });
    renderPage(<UpdateModal source={SOURCE} onClose={() => {}} />);

    await userEvent.type(screen.getByLabelText("JSON de la synthèse"), "nope");
    await userEvent.click(screen.getByRole("button", { name: "Importer" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("JSON invalide");
});

test("fills the field from the clipboard button", async () => {
    mockApi({ "GET /api/v1/auth/me": () => ({ status: 204 }) });
    const readText = vi.fn().mockResolvedValue('{"a": 1}');
    Object.defineProperty(navigator, "clipboard", { value: { readText }, configurable: true });
    try {
        renderPage(<UpdateModal source={SOURCE} onClose={vi.fn()} />);
        await userEvent.click(screen.getByRole("button", { name: "Coller depuis le presse-papiers" }));
        expect(screen.getByLabelText("JSON de la synthèse")).toHaveValue('{"a": 1}');
    } finally {
        Reflect.deleteProperty(navigator, "clipboard");
    }
});

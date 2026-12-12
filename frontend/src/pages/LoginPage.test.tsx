import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mockApi } from "@/test/mockApi";
import { renderPage } from "@/test/render";
import { LoginPage } from "./LoginPage";

test("refuses a wrong password", async () => {
    mockApi({
        "GET /api/v1/auth/me": () => ({ status: 401 }),
        "POST /api/v1/auth/login": () => ({ status: 401, body: { detail: "Mot de passe incorrect" } }),
    });
    renderPage(<LoginPage />, "/login");

    await userEvent.type(await screen.findByLabelText("Mot de passe"), "nope");
    await userEvent.click(screen.getByRole("button", { name: "Se connecter" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Mot de passe incorrect");
});

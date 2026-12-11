"""In-memory imitation of the Inter Gestion extranet, built from its real HTML shapes."""

from datetime import date

import httpx

from tests.sources.inter_gestion.fixtures import subscription_row, subscriptions_page

ACCOUNTS_LOGIN = "https://accounts.inter-gestion.com/login"
EXTRANET = "https://extranet.inter-gestion.com"
SESSION_COOKIE = "PHPSESSID"


class FakeExtranet:
    def __init__(
        self,
        subscription_ids: list[str],
        password: str = "secret",
        generates: bool = True,
        without_statement_ids: tuple[str, ...] = (),
    ) -> None:
        self.subscription_ids = subscription_ids
        self.without_statement_ids = without_statement_ids
        self.password = password
        self.generates = generates
        self.documents: dict[str, bytes] = {}
        self.generation_requests: list[dict[str, str]] = []

    def add_statement(self, subscription_id: str, statement_date: date) -> str:
        name = (
            f"Releve_Situation_LIFE_{subscription_id}_{statement_date:%d%m%Y}"
            f"-uuid{len(self.documents)}.pdf"
        )
        self.documents[name] = b"%PDF-1.6 " + name.encode()
        return name

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.startswith(ACCOUNTS_LOGIN):
            return self._login(request)
        if request.url.path == "/login_sso_callback":
            return self._sso_callback()
        if not request.headers.get("cookie", "").startswith(f"{SESSION_COOKIE}="):
            return httpx.Response(
                200,
                text=f'<script>document.location.href = "{ACCOUNTS_LOGIN}'
                "?redirect_uri=https%3A%2F%2Fextranet.inter-gestion.com"
                '%2Flogin_sso_callback";</script>',
            )
        path = request.url.path
        if path == "/souscriptions" and request.method == "POST":
            return self._generate(request)
        if path == "/souscriptions":
            rows = [
                subscription_row(i, with_statement=i not in self.without_statement_ids)
                for i in self.subscription_ids
            ]
            return httpx.Response(200, text=subscriptions_page(rows))
        if path == "/documents" and "annee" not in request.url.params:
            return httpx.Response(
                200,
                text='<a href="/documents?type=Relev%C3%A9+de+Situation'
                '&amp;id_produit=&amp;annee=2026">2026</a>',
            )
        if path == "/documents":
            links = "".join(
                f'<a href="/files/{name}" target="_blank">{name}</a>'
                f'<a href="/files/{name}"></a>'
                for name in self.documents
            )
            return httpx.Response(200, text=links)
        if path.startswith("/files/"):
            return httpx.Response(
                200, content=self.documents[path.removeprefix("/files/")]
            )
        return httpx.Response(404)

    def _login(self, request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200,
                text=f'<form method="POST" action="{ACCOUNTS_LOGIN}">'
                '<input type="hidden" name="_token" value="login-token">'
                '<input type="text" name="email"></form>',
            )
        form = dict(httpx.QueryParams(request.content.decode()))
        if form.get("_token") != "login-token" or form.get("password") != self.password:
            return httpx.Response(302, headers={"location": ACCOUNTS_LOGIN})
        return httpx.Response(
            302, headers={"location": f"{EXTRANET}/login_sso_callback?code=xyz"}
        )

    def _sso_callback(self) -> httpx.Response:
        return httpx.Response(
            302,
            headers={
                "location": f"{EXTRANET}/souscriptions",
                "set-cookie": f"{SESSION_COOKIE}=abc; path=/",
            },
        )

    def _generate(self, request: httpx.Request) -> httpx.Response:
        form = dict(httpx.QueryParams(request.content.decode()))
        self.generation_requests.append(form)
        if form["csrf_token"] != f"csrf-{form['id_souscription']}":
            return httpx.Response(403)
        if self.generates:
            self.add_statement(
                form["id_souscription"], date.fromisoformat(form["date_releve"])
            )
        return httpx.Response(200, text="<main></main>")


def make_http(fake: FakeExtranet) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(fake.handler), follow_redirects=True
    )

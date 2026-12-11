"""HTTP client for the Inter Gestion extranet (server-rendered PHP pages)."""

import html
import re
import time
from dataclasses import dataclass
from datetime import date
from urllib.parse import urljoin, urlparse

import httpx

EXTRANET_URL = "https://extranet.inter-gestion.com"
STATEMENT_DOCUMENT_TYPE = "Relevé de Situation"

_FORM_RE = re.compile(r"<form\b[^>]*>(?P<body>.*?)</form>", re.DOTALL | re.IGNORECASE)
_LOGIN_FORM_RE = re.compile(
    r'<form\b[^>]*action="(?P<action>[^"]+/login)"[^>]*>(?P<body>.*?)</form>',
    re.DOTALL | re.IGNORECASE,
)
_JS_REDIRECT_RE = re.compile(
    r'document\.location\.href\s*=\s*"(?P<url>https://accounts\.inter-gestion\.com/[^"]+)"'
)
_YEAR_LINK_RE = re.compile(r'href="(?P<href>/documents\?[^"]*annee=\d{4}[^"]*)"')
_FILE_LINK_RE = re.compile(
    r'href="(?P<href>/files/(?P<name>Releve_Situation_[^"/]+\.pdf))"'
)


class InterGestionError(Exception):
    pass


@dataclass(frozen=True)
class Subscription:
    id: str
    csrf_token: str


@dataclass(frozen=True)
class RemoteDocument:
    name: str
    url: str

    def is_statement_of(self, subscription_id: str, statement_date: date) -> bool:
        return f"_{subscription_id}_{statement_date:%d%m%Y}-" in self.name


class InterGestionClient:
    def __init__(
        self,
        http: httpx.Client,
        poll_attempts: int = 5,
        poll_delay_seconds: float = 2.0,
    ) -> None:
        self._http = http
        self._poll_attempts = poll_attempts
        self._poll_delay_seconds = poll_delay_seconds

    def login(self, email: str, password: str) -> None:
        # Starting from a protected page lets the extranet set up the SSO redirect
        login_page = self._get(f"{EXTRANET_URL}/souscriptions")
        # Anonymous requests get a 200 with a JavaScript redirect, not a 302
        if redirect := _JS_REDIRECT_RE.search(login_page.text):
            login_page = self._get(html.unescape(redirect["url"]))
        form = _LOGIN_FORM_RE.search(login_page.text)
        if not form:
            raise InterGestionError("Login form not found")
        response = self._http.post(
            html.unescape(form["action"]),
            data={
                "_token": _hidden_input(form["body"], "_token"),
                "email": email,
                "password": password,
            },
        )
        response.raise_for_status()
        if urlparse(str(response.url)).netloc != urlparse(EXTRANET_URL).netloc:
            raise InterGestionError("Login failed: still on the accounts site")

    def subscriptions_page(self) -> str:
        return self._get(f"{EXTRANET_URL}/souscriptions").text

    def list_subscriptions(self, page: str | None = None) -> list[Subscription]:
        page = page if page is not None else self.subscriptions_page()
        subscriptions = []
        for form in _FORM_RE.finditer(page):
            body = form["body"]
            if 'name="generer_releve_situation"' not in body:
                continue
            subscriptions.append(
                Subscription(
                    id=_hidden_input(body, "id_souscription"),
                    csrf_token=_hidden_input(body, "csrf_token"),
                )
            )
        return subscriptions

    def list_statements(self) -> list[RemoteDocument]:
        index = self._get(
            f"{EXTRANET_URL}/documents", params={"type": STATEMENT_DOCUMENT_TYPE}
        )
        documents: dict[str, RemoteDocument] = {}
        for year_link in dict.fromkeys(_YEAR_LINK_RE.findall(index.text)):
            year_page = self._get(urljoin(EXTRANET_URL, html.unescape(year_link)))
            for match in _FILE_LINK_RE.finditer(year_page.text):
                documents[match["name"]] = RemoteDocument(
                    name=match["name"], url=urljoin(EXTRANET_URL, match["href"])
                )
        return list(documents.values())

    def find_or_generate_statement(
        self, subscription: Subscription, statement_date: date
    ) -> RemoteDocument:
        if existing := self._find_statement(subscription.id, statement_date):
            return existing
        response = self._http.post(
            f"{EXTRANET_URL}/souscriptions",
            data={
                "csrf_token": subscription.csrf_token,
                "id_souscription": subscription.id,
                "date_releve": statement_date.isoformat(),
                "generer_releve_situation": "1",
            },
        )
        response.raise_for_status()
        for attempt in range(self._poll_attempts):
            if attempt:
                time.sleep(self._poll_delay_seconds)
            if generated := self._find_statement(subscription.id, statement_date):
                return generated
        raise InterGestionError(
            f"Statement of subscription {subscription.id} for {statement_date} "
            "did not appear in the documents list"
        )

    def download(self, document: RemoteDocument) -> bytes:
        response = self._get(document.url)
        if not response.content.startswith(b"%PDF"):
            raise InterGestionError(f"{document.name} is not a PDF")
        return response.content

    def _find_statement(
        self, subscription_id: str, statement_date: date
    ) -> RemoteDocument | None:
        return next(
            (
                document
                for document in self.list_statements()
                if document.is_statement_of(subscription_id, statement_date)
            ),
            None,
        )

    def _get(self, url: str, **kwargs) -> httpx.Response:
        response = self._http.get(url, **kwargs)
        response.raise_for_status()
        return response


def _hidden_input(form_body: str, name: str) -> str:
    for tag in re.findall(r"<input\b[^>]*>", form_body, re.IGNORECASE):
        if re.search(rf'\bname="{re.escape(name)}"', tag):
            value = re.search(r'\bvalue="([^"]*)"', tag)
            if value:
                return html.unescape(value.group(1))
    raise InterGestionError(f"Hidden input {name!r} not found")

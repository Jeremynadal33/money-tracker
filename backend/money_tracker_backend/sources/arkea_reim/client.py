"""HTTP client for the Arkéa REIM associate area (monespace.arkea-reim.immo).

The site is a single-page app: it signs in with a session cookie, trades it for
an OAuth token through the authorization code flow, then calls a JSON API.
"""

from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx

API_URL = "https://api-monespace.arkea-reim.immo"
# Public values served to every visitor by https://monespace.arkea-reim.immo/config.js
CLIENT_ID = "830a8ea1f6a518b6b5ca5d781075c383"
REDIRECT_URI = "https://monespace.arkea-reim.immo/authorization"
_HEADERS = {"Origin": "https://monespace.arkea-reim.immo"}


class ArkeaReimError(Exception):
    pass


class ArkeaReimClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http
        self._access_token: str | None = None
        self._person_id: str | None = None

    def login(self, email: str, password: str) -> None:
        signin = self._http.post(
            f"{API_URL}/api/v1/signin",
            data={"email": email, "password": password},
            headers=_HEADERS,
        )
        if signin.status_code in (400, 401, 403, 422):
            raise ArkeaReimError("Login refused: wrong email or password")
        signin.raise_for_status()
        if "json" in signin.headers.get("content-type", "") and signin.json().get(
            "mfa_required"
        ):
            raise ArkeaReimError(
                "Login needs a second factor, which the app cannot give"
            )
        code = self._authorization_code()
        token = self._http.post(
            f"{API_URL}/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": CLIENT_ID,
                "redirect_uri": REDIRECT_URI,
                "code": code,
            },
            headers=_HEADERS,
        )
        token.raise_for_status()
        self._access_token = token.json()["access_token"]
        self._person_id = self.get("/api/v1/me")["data"]["person_id"]

    def assets(self) -> dict[str, Any]:
        return self.get(f"/api/v1/persons/{self._person()}/assets")

    def financial_history(self) -> dict[str, Any]:
        return self.get(f"/api/v1/persons/{self._person()}/financial_history")

    def get(self, path: str) -> Any:
        if self._access_token is None:
            raise ArkeaReimError("Not logged in")
        response = self._http.get(
            f"{API_URL}{path}",
            headers={
                "Authorization": f"Bearer {self._access_token}",
                "Accept": "application/json",
            },
        )
        response.raise_for_status()
        return response.json()

    def _person(self) -> str:
        if self._person_id is None:
            raise ArkeaReimError("Not logged in")
        return self._person_id

    def _authorization_code(self) -> str:
        response = self._http.get(
            f"{API_URL}/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": CLIENT_ID,
                "redirect_uri": REDIRECT_URI,
                "state": "money-tracker",
            },
            headers=_HEADERS,
            follow_redirects=False,
        )
        code = parse_qs(urlparse(response.headers.get("location", "")).query).get(
            "code"
        )
        if not code:
            raise ArkeaReimError("No authorization code after the login")
        return code[0]

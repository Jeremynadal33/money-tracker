"""HTTP client for the Mon Petit Placement API behind app.monpetitplacement.fr."""

from typing import Any

import httpx

API_URL = "https://api.monpetitplacement.fr"
TOKEN_URL = (
    "https://sso.monpetitplacement.fr/realms/mpp-prod/protocol/openid-connect/token"
)
CLIENT_ID = "mpp-app"


class MonPetitPlacementError(Exception):
    pass


class MonPetitPlacementClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http
        self._access_token: str | None = None

    def login(self, email: str, password: str) -> None:
        response = self._http.post(
            TOKEN_URL,
            data={
                "client_id": CLIENT_ID,
                "grant_type": "password",
                "username": email,
                "password": password,
            },
        )
        if response.status_code in (400, 401):
            reason = response.json().get("error_description", response.text)
            raise MonPetitPlacementError(f"Login refused: {reason}")
        response.raise_for_status()
        self._access_token = response.json()["access_token"]

    def account_paths(self) -> list[str]:
        return self.get("/v1/me")["userInvestmentAccounts"]

    def account_snapshot(self, account_path: str) -> dict[str, Any]:
        """Return the raw responses behind the account "details" page, by path."""
        account = self.get(account_path)
        paths = [
            account["provider"],
            account["providerContractType"],
            account["managementMode"],
            f"{account_path}/user_financial_capital",
            f"{account_path}/products_current_values",
        ]
        return {
            "account": account_path,
            "responses": {account_path: account, **{p: self.get(p) for p in paths}},
        }

    def get(self, path: str) -> Any:
        if self._access_token is None:
            raise MonPetitPlacementError("Not logged in")
        response = self._http.get(
            f"{API_URL}{path}",
            headers={
                "Authorization": f"Bearer {self._access_token}",
                "Accept": "application/json",
            },
        )
        response.raise_for_status()
        return response.json()

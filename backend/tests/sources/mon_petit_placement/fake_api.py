"""In-memory imitation of the Mon Petit Placement SSO and API."""

from urllib.parse import parse_qs

import httpx

from money_tracker_backend.sources.mon_petit_placement.client import (
    API_URL,
    TOKEN_URL,
)
from tests.sources.mon_petit_placement.fixtures import responses

ACCESS_TOKEN = "fake-access-token"


class FakeApi:
    def __init__(self, password: str = "secret") -> None:
        self.password = password
        self.responses = responses()
        self.token_requests: list[dict[str, list[str]]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == TOKEN_URL:
            form = parse_qs(request.content.decode())
            self.token_requests.append(form)
            if form["password"] != [self.password]:
                return httpx.Response(
                    401,
                    json={
                        "error": "invalid_grant",
                        "error_description": "Invalid user credentials",
                    },
                )
            return httpx.Response(200, json={"access_token": ACCESS_TOKEN})
        if request.headers.get("Authorization") != f"Bearer {ACCESS_TOKEN}":
            return httpx.Response(401)
        path = url.removeprefix(API_URL)
        if path not in self.responses:
            return httpx.Response(404)
        return httpx.Response(200, json=self.responses[path])


def make_http(fake: FakeApi) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(fake.handler))

import httpx

from tests.sources.arkea_reim.fixtures import ASSETS, HISTORY

PERSON_ID = "person-1"


class FakeApi:
    def __init__(self, mfa: bool = False, refuse: bool = False) -> None:
        self.mfa = mfa
        self.refuse = refuse
        self.token_requests: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/v1/signin":
            if self.refuse:
                return httpx.Response(401, json={"message": "no"})
            if self.mfa:
                return httpx.Response(200, json={"mfa_required": True})
            return httpx.Response(200, text="Logged in.")
        if path == "/oauth/authorize":
            return httpx.Response(
                302,
                headers={
                    "location": "https://monespace.example/authorization?code=abc"
                },
            )
        if path == "/oauth/token":
            self.token_requests.append(
                dict(httpx.QueryParams(request.content.decode()))
            )
            return httpx.Response(200, json={"access_token": "token"})
        if request.headers.get("authorization") != "Bearer token":
            return httpx.Response(401)
        if path == "/api/v1/me":
            return httpx.Response(200, json={"data": {"person_id": PERSON_ID}})
        if path == f"/api/v1/persons/{PERSON_ID}/assets":
            return httpx.Response(200, json=ASSETS)
        if path == f"/api/v1/persons/{PERSON_ID}/financial_history":
            return httpx.Response(200, json=HISTORY)
        return httpx.Response(404)


def make_http(fake: FakeApi) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(fake))

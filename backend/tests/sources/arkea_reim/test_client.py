import pytest

from money_tracker_backend.sources.arkea_reim.client import (
    CLIENT_ID,
    ArkeaReimClient,
    ArkeaReimError,
)
from tests.sources.arkea_reim.fake_api import FakeApi, make_http
from tests.sources.arkea_reim.fixtures import ASSETS, HISTORY


def test_login_trades_the_session_for_a_token() -> None:
    fake = FakeApi()
    client = ArkeaReimClient(make_http(fake))

    client.login("me@example.com", "secret")

    form = fake.token_requests[0]
    assert form["grant_type"] == "authorization_code"
    assert form["client_id"] == CLIENT_ID
    assert form["code"] == "abc"
    assert client.assets() == ASSETS
    assert client.financial_history() == HISTORY


def test_login_reports_refused_credentials() -> None:
    client = ArkeaReimClient(make_http(FakeApi(refuse=True)))

    with pytest.raises(ArkeaReimError, match="Login refused"):
        client.login("me@example.com", "wrong")


def test_login_reports_a_second_factor() -> None:
    client = ArkeaReimClient(make_http(FakeApi(mfa=True)))

    with pytest.raises(ArkeaReimError, match="second factor"):
        client.login("me@example.com", "secret")


def test_requests_need_a_login() -> None:
    with pytest.raises(ArkeaReimError, match="Not logged in"):
        ArkeaReimClient(make_http(FakeApi())).assets()

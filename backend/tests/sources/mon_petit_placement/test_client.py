import pytest

from money_tracker_backend.sources.mon_petit_placement.client import (
    MonPetitPlacementClient,
    MonPetitPlacementError,
)
from tests.sources.mon_petit_placement.fake_api import FakeApi, make_http
from tests.sources.mon_petit_placement.fixtures import (
    ACCOUNT_PATH,
    PROVIDER_PATH,
)


def test_login_uses_the_password_grant_of_the_app_client() -> None:
    fake = FakeApi()

    MonPetitPlacementClient(make_http(fake)).login("me@example.com", "secret")

    form = fake.token_requests[0]
    assert form["client_id"] == ["mpp-app"]
    assert form["grant_type"] == ["password"]
    assert form["username"] == ["me@example.com"]


def test_login_reports_refused_credentials() -> None:
    client = MonPetitPlacementClient(make_http(FakeApi()))

    with pytest.raises(MonPetitPlacementError, match="Invalid user credentials"):
        client.login("me@example.com", "wrong")


def test_requests_need_a_login() -> None:
    with pytest.raises(MonPetitPlacementError, match="Not logged in"):
        MonPetitPlacementClient(make_http(FakeApi())).account_paths()


def test_account_snapshot_bundles_the_details_page_responses() -> None:
    client = MonPetitPlacementClient(make_http(FakeApi()))
    client.login("me@example.com", "secret")

    snapshot = client.account_snapshot(client.account_paths()[0])

    assert snapshot["account"] == ACCOUNT_PATH
    assert sorted(snapshot["responses"]) == sorted(
        [
            ACCOUNT_PATH,
            PROVIDER_PATH,
            "/v1/provider_contract_types/1edc7097-0000-6000-8000-000000000003",
            "/v1/management_modes/0190bbbb-0000-7000-8000-000000000004",
            f"{ACCOUNT_PATH}/user_financial_capital",
            f"{ACCOUNT_PATH}/products_current_values",
        ]
    )

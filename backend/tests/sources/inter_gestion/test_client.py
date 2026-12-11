from datetime import date

import pytest

from money_tracker_backend.sources.inter_gestion.client import (
    InterGestionClient,
    InterGestionError,
    RemoteDocument,
    Subscription,
)
from tests.sources.inter_gestion.fake_extranet import FakeExtranet, make_http

DAY = date(2026, 12, 11)


def logged_in_client(fake: FakeExtranet) -> InterGestionClient:
    client = InterGestionClient(make_http(fake), poll_delay_seconds=0)
    client.login("me@example.com", "secret")
    return client


def test_login_rejects_wrong_password() -> None:
    client = InterGestionClient(make_http(FakeExtranet(["1"])))
    with pytest.raises(InterGestionError, match="Login failed"):
        client.login("me@example.com", "wrong")


def test_list_subscriptions_reads_statement_forms() -> None:
    client = logged_in_client(FakeExtranet(["40001", "40002"]))

    assert client.list_subscriptions() == [
        Subscription(id="40001", csrf_token="csrf-40001"),
        Subscription(id="40002", csrf_token="csrf-40002"),
    ]


def test_list_statements_deduplicates_links() -> None:
    fake = FakeExtranet(["1"])
    name = fake.add_statement("1", DAY)

    assert logged_in_client(fake).list_statements() == [
        RemoteDocument(
            name=name, url=f"https://extranet.inter-gestion.com/files/{name}"
        )
    ]


def test_find_or_generate_reuses_existing_statement() -> None:
    fake = FakeExtranet(["1"])
    name = fake.add_statement("1", DAY)
    client = logged_in_client(fake)

    document = client.find_or_generate_statement(client.list_subscriptions()[0], DAY)

    assert document.name == name
    assert fake.generation_requests == []


def test_find_or_generate_generates_missing_statement() -> None:
    fake = FakeExtranet(["1"])
    fake.add_statement("1", date(2026, 11, 11))
    client = logged_in_client(fake)

    document = client.find_or_generate_statement(client.list_subscriptions()[0], DAY)

    assert document.is_statement_of("1", DAY)
    assert fake.generation_requests == [
        {
            "csrf_token": "csrf-1",
            "id_souscription": "1",
            "date_releve": "2026-12-11",
            "generer_releve_situation": "1",
        }
    ]


def test_find_or_generate_fails_when_statement_never_appears() -> None:
    client = logged_in_client(FakeExtranet(["1"], generates=False))

    with pytest.raises(InterGestionError, match="did not appear"):
        client.find_or_generate_statement(client.list_subscriptions()[0], DAY)


def test_download_returns_pdf_bytes() -> None:
    fake = FakeExtranet(["1"])
    fake.add_statement("1", DAY)
    client = logged_in_client(fake)

    assert client.download(client.list_statements()[0]).startswith(b"%PDF")


def test_statement_matching_does_not_confuse_subscription_ids() -> None:
    document = RemoteDocument(
        name="Releve_Situation_LIFE_140001_11122026-x.pdf", url=""
    )

    assert not document.is_statement_of("40001", DAY)
    assert document.is_statement_of("140001", DAY)

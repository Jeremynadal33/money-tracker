from fastapi.testclient import TestClient
from sqlmodel import Session

from money_tracker_backend.models import Owner

URL = "/api/v1/admin/ownerships"


def _other_owner(db: Session) -> int:
    other = Owner(name="Autre")
    db.add(other)
    db.commit()
    return other.id


def _body(shares: list[tuple[int, str]], start: str = "2024-01-01") -> dict:
    return {
        "contract_key": "abeille:A1",
        "effective_from": start,
        "shares": [{"owner_id": o, "share_percent": p} for o, p in shares],
    }


def test_several_owners_can_share_a_contract(
    logged_in: TestClient, db: Session
) -> None:
    other = _other_owner(db)

    response = logged_in.post(URL, json=_body([(1, "60"), (other, "40")]))

    assert response.status_code == 201
    assert [s["owner_id"] for s in response.json()["shares"]] == [1, other]
    assert len(logged_in.get(URL).json()) == 1


def test_shares_must_total_100(logged_in: TestClient, db: Session) -> None:
    other = _other_owner(db)

    response = logged_in.post(URL, json=_body([(1, "60"), (other, "30")]))

    assert response.status_code == 409
    assert "90" in response.json()["detail"]
    assert logged_in.get(URL).json() == []


def test_an_owner_appears_once_per_period(logged_in: TestClient) -> None:
    response = logged_in.post(URL, json=_body([(1, "50"), (1, "50")]))

    assert response.status_code == 422


def test_unknown_owner_is_refused(logged_in: TestClient) -> None:
    response = logged_in.post(URL, json=_body([(99, "100")]))

    assert response.status_code == 422


def test_update_replaces_the_shares(logged_in: TestClient, db: Session) -> None:
    other = _other_owner(db)
    created = logged_in.post(URL, json=_body([(1, "60"), (other, "40")])).json()

    updated = logged_in.put(f"{URL}/{created['id']}", json=_body([(1, "100")]))

    assert updated.status_code == 200
    assert [s["owner_id"] for s in updated.json()["shares"]] == [1]
    assert len(logged_in.get(URL).json()) == 1


def test_refused_update_keeps_the_previous_shares(
    logged_in: TestClient, db: Session
) -> None:
    other = _other_owner(db)
    created = logged_in.post(URL, json=_body([(1, "60"), (other, "40")])).json()

    refused = logged_in.put(f"{URL}/{created['id']}", json=_body([(1, "60")]))

    assert refused.status_code == 409
    assert len(logged_in.get(URL).json()[0]["shares"]) == 2


def test_overlapping_periods_are_refused(logged_in: TestClient) -> None:
    logged_in.post(URL, json=_body([(1, "100")]))

    response = logged_in.post(URL, json=_body([(1, "100")], start="2024-01-01"))

    assert response.status_code == 409


def test_delete_removes_every_owner_of_the_period(
    logged_in: TestClient, db: Session
) -> None:
    other = _other_owner(db)
    created = logged_in.post(URL, json=_body([(1, "60"), (other, "40")])).json()

    assert logged_in.delete(f"{URL}/{created['id']}").status_code == 204
    assert logged_in.get(URL).json() == []


def test_deleting_a_middle_period_cannot_leave_a_gap(logged_in: TestClient) -> None:
    logged_in.post(URL, json={**_body([(1, "100")]), "effective_to": "2024-12-31"})
    middle = logged_in.post(
        URL,
        json={
            **_body([(1, "100")], start="2025-01-01"),
            "effective_to": "2025-12-31",
        },
    ).json()
    logged_in.post(URL, json=_body([(1, "100")], start="2026-01-01"))

    response = logged_in.delete(f"{URL}/{middle['id']}")

    assert response.status_code == 409
    assert len(logged_in.get(URL).json()) == 3


def test_generic_reference_route_no_longer_edits_ownerships(
    logged_in: TestClient,
) -> None:
    response = logged_in.post(
        "/api/v1/admin/references/ownerships",
        json={
            "contract_key": "abeille:A1",
            "owner_id": 1,
            "share_percent": "50",
            "effective_from": "2024-01-01",
        },
    )

    assert response.status_code == 405


def test_a_later_period_replaces_the_whole_previous_one(
    logged_in: TestClient, db: Session
) -> None:
    other = _other_owner(db)
    logged_in.post(URL, json=_body([(1, "50"), (other, "50")]))

    response = logged_in.post(URL, json=_body([(1, "100")], start="2026-11-01"))

    assert response.status_code == 201

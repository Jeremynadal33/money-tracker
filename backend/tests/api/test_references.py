from fastapi.testclient import TestClient

RATES = "/api/v1/admin/references/savings_rates"


def test_seeded_references_are_listed(logged_in: TestClient) -> None:
    rows = logged_in.get("/api/v1/admin/references/asset_classes").json()

    assert any(row["support"] == "Livret A" for row in rows)


def test_overlapping_period_is_refused(logged_in: TestClient) -> None:
    [latest, *_] = [
        r for r in logged_in.get(RATES).json() if r["product"] == "Livret A"
    ]

    response = logged_in.post(
        RATES,
        json={
            "product": "Livret A",
            "effective_from": latest["effective_from"],
            "rate_percent": "9",
            "source": "test",
        },
    )

    assert response.status_code == 409


def test_rows_can_be_created_updated_and_deleted(logged_in: TestClient) -> None:
    created = logged_in.post(
        RATES,
        json={
            "product": "Livret Engagé Sociétaire",
            "effective_from": "2026-01-01",
            "rate_percent": "1.2",
            "source": "page du livret",
        },
    )
    assert created.status_code == 201
    row_id = created.json()["id"]

    updated = logged_in.put(f"{RATES}/{row_id}", json={"effective_to": "2026-06-30"})
    assert updated.json()["effective_to"] == "2026-06-30"

    assert logged_in.delete(f"{RATES}/{row_id}").status_code == 204


def test_invalid_row_is_refused(logged_in: TestClient) -> None:
    response = logged_in.post(RATES, json={"product": "Livret A"})

    assert response.status_code == 422


def test_scheduled_payment_allocation_must_total_100(logged_in: TestClient) -> None:
    response = logged_in.post(
        "/api/v1/admin/references/scheduled_payments",
        json={
            "contract_key": "abeille:A1",
            "amount_cents": 15000,
            "day_of_month": 10,
            "effective_from": "2024-04-02",
            "allocations": [{"support": "Fonds A", "percent": "60"}],
        },
    )

    assert response.status_code == 422


def test_export_gives_a_csv(logged_in: TestClient) -> None:
    response = logged_in.get(f"{RATES}/export")

    assert response.headers["content-type"].startswith("text/csv")
    assert response.text.startswith("product,effective_from,effective_to")


def test_default_owner_exists(logged_in: TestClient) -> None:
    assert logged_in.get("/api/v1/admin/owners").json() == [
        {"id": 1, "name": "Moi", "is_default": True}
    ]

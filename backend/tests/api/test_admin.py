from fastapi.testclient import TestClient

from tests.sources.credit_agricole.fixtures import SYNTHESIS_JSON


def test_sources_describe_how_to_update_them(logged_in: TestClient) -> None:
    sources = {s["name"]: s for s in logged_in.get("/api/v1/admin/sources").json()}

    assert sources["credit_agricole"]["mode"] == "paste"
    assert sources["abeille"]["stale"] is True
    assert sources["abeille"]["procedure"]


def test_paste_runs_in_the_background(logged_in: TestClient) -> None:
    response = logged_in.post(
        "/api/v1/admin/sources/credit_agricole/paste", json={"text": SYNTHESIS_JSON}
    )
    logged_in.app.state.runner.wait()

    assert response.status_code == 202
    [run] = logged_in.get("/api/v1/admin/runs").json()
    assert run["status"] == "success"
    contracts = logged_in.get("/api/v1/contracts").json()
    assert {c["provider"] for c in contracts} == {"Crédit Agricole"}


def test_invalid_paste_is_refused(logged_in: TestClient) -> None:
    response = logged_in.post(
        "/api/v1/admin/sources/credit_agricole/paste", json={"text": "<html>"}
    )

    assert response.status_code == 422


def test_upload_must_be_a_pdf(logged_in: TestClient) -> None:
    response = logged_in.post(
        "/api/v1/admin/sources/abeille/upload",
        files={"file": ("releve.pdf", b"nope", "application/pdf")},
    )

    assert response.status_code == 422


def test_refresh_is_only_for_fetchable_sources(logged_in: TestClient) -> None:
    assert logged_in.post("/api/v1/admin/sources/abeille/refresh").status_code == 404


def test_actions_from_another_site_are_refused(logged_in: TestClient) -> None:
    response = logged_in.post(
        "/api/v1/admin/sources/inter_gestion/refresh",
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403

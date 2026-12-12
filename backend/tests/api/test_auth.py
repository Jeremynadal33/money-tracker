from fastapi.testclient import TestClient

from tests.api.conftest import PASSWORD


def test_me_is_refused_without_session(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_with_the_password_opens_a_session(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", data={"password": PASSWORD})

    assert response.status_code == 204
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").status_code == 204


def test_login_with_a_wrong_password_is_refused(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", data={"password": "nope"})

    assert response.status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_from_another_site_is_refused(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        data={"password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403


def test_logout_closes_the_session(logged_in: TestClient) -> None:
    assert logged_in.post("/api/v1/auth/logout").status_code == 204
    assert logged_in.get("/api/v1/auth/me").status_code == 401


def test_a_forged_token_is_refused(client: TestClient) -> None:
    client.cookies.set("session", "not-a-jwt")

    assert client.get("/api/v1/auth/me").status_code == 401

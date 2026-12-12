from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session

from money_tracker_backend.core.config import settings
from money_tracker_backend.core.database import init_db
from money_tracker_backend.main import create_app

PASSWORD = "correct horse"


@pytest.fixture
def engine() -> Engine:
    from sqlmodel import create_engine

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    init_db(engine)
    return engine


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[TestClient]:
    monkeypatch.setattr(settings, "APP_PASSWORD", SecretStr(PASSWORD))
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    with TestClient(create_app(engine)) as test_client:
        yield test_client


@pytest.fixture
def logged_in(client: TestClient) -> TestClient:
    response = client.post("/api/v1/auth/login", data={"password": PASSWORD})
    assert response.status_code == 204
    return client

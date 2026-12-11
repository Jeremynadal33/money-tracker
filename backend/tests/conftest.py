from collections.abc import Iterator

import pytest
from sqlmodel import Session

from money_tracker_backend.core.database import get_engine, init_db


@pytest.fixture
def session() -> Iterator[Session]:
    engine = get_engine("sqlite://")
    init_db(engine)
    with Session(engine) as session:
        yield session

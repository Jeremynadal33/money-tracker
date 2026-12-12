from sqlalchemy import Engine
from sqlmodel import SQLModel, create_engine

from money_tracker_backend.core.config import settings


def get_engine(url: str = settings.DATABASE_URL) -> Engine:
    # The API serves requests and runs ingestions from several threads
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


def init_db(engine: Engine) -> None:
    # Importing the models registers their tables on SQLModel.metadata
    import money_tracker_backend.models  # noqa: F401

    SQLModel.metadata.create_all(engine)

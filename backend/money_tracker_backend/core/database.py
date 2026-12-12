import logging

from sqlalchemy import Engine, event, inspect, text
from sqlmodel import SQLModel, create_engine

from money_tracker_backend.core.config import settings

logger = logging.getLogger(__name__)


def get_engine(url: str = settings.DATABASE_URL) -> Engine:
    # The API serves requests and runs ingestions from several threads
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)
    if url.startswith("sqlite:///"):
        # Lets the dashboard read while an ingestion writes
        event.listen(engine, "connect", _use_write_ahead_log)
    return engine


def _use_write_ahead_log(connection, _record) -> None:
    connection.execute("PRAGMA journal_mode=WAL")


def init_db(engine: Engine) -> None:
    # Importing the models registers their tables on SQLModel.metadata
    import money_tracker_backend.models  # noqa: F401

    SQLModel.metadata.create_all(engine)
    _add_missing_nullable_columns(engine)


def _add_missing_nullable_columns(engine: Engine) -> None:
    """Bring existing tables up to date with columns added to their model since.

    create_all only creates missing tables. Nullable columns are the only
    change that is safe to apply blindly; anything else needs a migration.
    """
    inspector = inspect(engine)
    with engine.begin() as connection:
        for table in SQLModel.metadata.sorted_tables:
            existing = {column["name"] for column in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                if not column.nullable:
                    raise RuntimeError(
                        f"{table.name}.{column.name} is missing and not nullable"
                    )
                column_type = column.type.compile(engine.dialect)
                connection.execute(
                    text(
                        f'ALTER TABLE "{table.name}" '
                        f'ADD COLUMN "{column.name}" {column_type}'
                    )
                )
                logger.info("Added column %s.%s", table.name, column.name)

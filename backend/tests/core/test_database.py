from sqlalchemy import inspect, text

from money_tracker_backend.core.database import get_engine, init_db


def test_init_db_adds_nullable_columns_missing_from_an_existing_table() -> None:
    engine = get_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE reference_savings_rate (id INTEGER PRIMARY KEY, "
                "product VARCHAR NOT NULL, effective_from DATE NOT NULL, "
                "rate_percent NUMERIC NOT NULL, source VARCHAR NOT NULL, "
                "ingested_at DATETIME NOT NULL)"
            )
        )

    init_db(engine)

    columns = {c["name"] for c in inspect(engine).get_columns("reference_savings_rate")}
    assert "effective_to" in columns

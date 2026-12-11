import json
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from sqlmodel import Session, select

from money_tracker_backend.core.database import get_engine, init_db
from money_tracker_backend.models import (
    BronzeDocument,
    SilverInterGestionDividend,
    SilverInterGestionPayment,
    SilverInterGestionStatement,
    SilverInterGestionSubscription,
)
from money_tracker_backend.sources.inter_gestion.silver import load_silver
from money_tracker_backend.sources.inter_gestion.statement import (
    Statement,
    StatementLine,
    parse_statement,
)
from tests.sources.inter_gestion.fixtures import (
    STATEMENT_TABLES,
    STATEMENT_TEXT,
    subscription_row,
    subscriptions_page,
)

DECEMBER = parse_statement(STATEMENT_TEXT, STATEMENT_TABLES)
JANUARY = replace(
    DECEMBER,
    statement_date=date(2027, 1, 11),
    dividends=[
        StatementLine(date(2026, 12, 25), "CRISTAL Life DIV Novembre 2026", 5600),
        *DECEMBER.dividends,
    ],
)

INGESTED_AT = datetime(2026, 12, 12, 8, 0, tzinfo=UTC)


@pytest.fixture
def session() -> Session:
    engine = get_engine("sqlite://")
    init_db(engine)
    with Session(engine) as session:
        yield session


def _write_pdf(bronze_dir: Path, run: str, name: str, content: bytes) -> Path:
    path = bronze_dir / "inter_gestion" / run / name
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    return path


def _parser(statements: dict[str, Statement]):
    return lambda path: statements[path.name]


def test_load_registers_bronze_and_silver(session: Session, tmp_path: Path) -> None:
    _write_pdf(tmp_path, "2026-12-11", "Releve_Situation_LIFE_1.pdf", b"dec")

    loaded = load_silver(
        session, tmp_path, _parser({"Releve_Situation_LIFE_1.pdf": DECEMBER})
    )

    assert loaded == 1
    document = session.exec(select(BronzeDocument)).one()
    assert document.source == "inter_gestion"
    assert document.relative_path == (
        "inter_gestion/2026-12-11/Releve_Situation_LIFE_1.pdf"
    )
    statement = session.exec(select(SilverInterGestionStatement)).one()
    assert statement.bronze_document_id == document.id
    assert statement.withdrawal_value_cents == 1173462
    assert len(session.exec(select(SilverInterGestionDividend)).all()) == 2
    assert len(session.exec(select(SilverInterGestionPayment)).all()) == 2


def test_load_skips_already_registered_files(session: Session, tmp_path: Path) -> None:
    _write_pdf(tmp_path, "2026-12-11", "Releve_Situation_LIFE_1.pdf", b"dec")
    parse = _parser({"Releve_Situation_LIFE_1.pdf": DECEMBER})

    load_silver(session, tmp_path, parse)
    assert load_silver(session, tmp_path, parse) == 0
    assert len(session.exec(select(SilverInterGestionStatement)).all()) == 1


def test_load_deduplicates_lines_across_statements(
    session: Session, tmp_path: Path
) -> None:
    _write_pdf(tmp_path, "2026-12-11", "Releve_Situation_LIFE_1.pdf", b"dec")
    _write_pdf(tmp_path, "2027-01-11", "Releve_Situation_LIFE_2.pdf", b"jan")

    loaded = load_silver(
        session,
        tmp_path,
        _parser(
            {
                "Releve_Situation_LIFE_1.pdf": DECEMBER,
                "Releve_Situation_LIFE_2.pdf": JANUARY,
            }
        ),
    )

    assert loaded == 2
    dividends = session.exec(
        select(SilverInterGestionDividend).order_by(SilverInterGestionDividend.paid_on)
    ).all()
    assert [d.amount_cents for d in dividends] == [4591, 4718, 5600]
    december_id, january_id = (
        s.id
        for s in session.exec(
            select(SilverInterGestionStatement).order_by(
                SilverInterGestionStatement.statement_date
            )
        )
    )
    assert [d.first_seen_statement_id for d in dividends] == [
        december_id,
        december_id,
        january_id,
    ]
    assert len(session.exec(select(SilverInterGestionPayment)).all()) == 2


def test_load_ignores_other_sources(session: Session, tmp_path: Path) -> None:
    other = tmp_path / "other_source" / "Releve_Situation_X.pdf"
    other.parent.mkdir(parents=True)
    other.write_bytes(b"x")

    assert load_silver(session, tmp_path, _parser({})) == 0


def _write_page(bronze_dir: Path, run: str, page: str, fetched_at: str) -> Path:
    path = bronze_dir / "inter_gestion" / run / "souscriptions.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page)
    path.with_name("souscriptions.html.meta.json").write_text(
        json.dumps({"url": None, "fetched_at": fetched_at, "sha256": "x"})
    )
    return path


def test_load_subscriptions_page_keeps_lines_without_statement(
    session: Session, tmp_path: Path
) -> None:
    page = subscriptions_page(
        [
            subscription_row("40001"),
            subscription_row("40003", product="CRISTAL Care", with_statement=False),
        ]
    )
    _write_page(tmp_path, "2026-12-11T093000Z", page, "2026-12-11T09:30:00+00:00")

    assert load_silver(session, tmp_path, _parser({})) == 1
    session.expire_all()
    rows = session.exec(
        select(SilverInterGestionSubscription).order_by(
            SilverInterGestionSubscription.subscription_number
        )
    ).all()
    assert [(r.subscription_number, r.product, r.has_statement) for r in rows] == [
        ("40001", "CRISTAL Life", True),
        ("40003", "CRISTAL Care", False),
    ]
    assert rows[0].captured_at == datetime(2026, 12, 11, 9, 30, tzinfo=UTC)


def test_load_stamps_every_row_with_the_run_ingested_at(
    session: Session, tmp_path: Path
) -> None:
    _write_pdf(tmp_path, "2026-12-11", "Releve_Situation_LIFE_1.pdf", b"dec")
    _write_page(
        tmp_path,
        "2026-12-11",
        subscriptions_page([subscription_row("10001")]),
        "2026-12-11T09:30:00+00:00",
    )

    load_silver(
        session,
        tmp_path,
        _parser({"Releve_Situation_LIFE_1.pdf": DECEMBER}),
        now=lambda: INGESTED_AT,
    )
    session.expire_all()

    for model in (
        BronzeDocument,
        SilverInterGestionSubscription,
        SilverInterGestionStatement,
        SilverInterGestionDividend,
        SilverInterGestionPayment,
    ):
        rows = session.exec(select(model)).all()
        assert rows
        assert {row.ingested_at for row in rows} == {INGESTED_AT}

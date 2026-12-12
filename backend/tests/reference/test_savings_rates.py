from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlmodel import Session, select

from money_tracker_backend.core.config import settings
from money_tracker_backend.models import ReferenceSavingsRate
from money_tracker_backend.reference.savings_rates import (
    load_savings_rates,
    read_savings_rates,
)

HEADER = "product,effective_from,rate_percent,source\n"
NOW = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)


def _csv(tmp_path: Path, rows: str, header: str = HEADER) -> Path:
    path = tmp_path / "savings_rates.csv"
    path.write_text(header + rows)
    return path


def test_read_savings_rates(tmp_path: Path) -> None:
    path = _csv(tmp_path, "Livret A,2026-08-01,1.70,https://example.com\n")

    [rate] = read_savings_rates(path)

    assert rate.product == "Livret A"
    assert rate.effective_from == date(2026, 8, 1)
    assert rate.rate_percent == Decimal("1.70")


def test_read_savings_rates_rejects_unexpected_columns(tmp_path: Path) -> None:
    path = _csv(tmp_path, "Livret A,2026-08-01,1.70\n", header="product,date,rate\n")

    with pytest.raises(ValueError, match="columns"):
        read_savings_rates(path)


def test_read_savings_rates_rejects_duplicates(tmp_path: Path) -> None:
    path = _csv(
        tmp_path,
        "Livret A,2026-08-01,1.70,a\nLivret A,2026-08-01,1.50,b\n",
    )

    with pytest.raises(ValueError, match="twice"):
        read_savings_rates(path)


def test_load_replaces_previous_rates(session: Session, tmp_path: Path) -> None:
    load_savings_rates(session, _csv(tmp_path, "Livret A,2026-02-01,1.50,a\n"))

    loaded = load_savings_rates(
        session,
        _csv(tmp_path, "Livret A,2026-08-01,1.70,b\nLDD Solidaire,2026-08-01,1.70,b\n"),
        now=lambda: NOW,
    )

    assert loaded == 2
    session.expire_all()
    rows = session.exec(select(ReferenceSavingsRate)).all()
    assert {(r.product, r.effective_from) for r in rows} == {
        ("Livret A", date(2026, 8, 1)),
        ("LDD Solidaire", date(2026, 8, 1)),
    }
    assert {r.ingested_at for r in rows} == {NOW}


def test_repository_file_is_valid() -> None:
    assert read_savings_rates(settings.REFERENCE_DIR / "savings_rates.csv")

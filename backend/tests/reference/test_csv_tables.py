from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlmodel import Session, select

from money_tracker_backend.core.config import REPO_ROOT
from money_tracker_backend.models import ReferenceAssetClass, ReferenceSavingsRate
from money_tracker_backend.reference.csv_tables import (
    SAVINGS_RATES,
    TABLES,
    replace_from_csv,
    seed_empty_tables,
)

HEADER = "product,effective_from,effective_to,rate_percent,source\n"


def _csv(tmp_path: Path, rows: str, header: str = HEADER) -> Path:
    path = tmp_path / "savings_rates.csv"
    path.write_text(header + rows)
    return path


def test_read_parses_typed_columns(tmp_path: Path) -> None:
    path = _csv(tmp_path, "Livret A,2026-08-01,2027-01-31,1.70,https://example.com\n")

    [rate] = SAVINGS_RATES.read(path)

    assert rate.effective_from == date(2026, 8, 1)
    assert rate.effective_to == date(2027, 1, 31)
    assert rate.rate_percent == Decimal("1.70")


def test_read_rejects_unexpected_columns(tmp_path: Path) -> None:
    path = _csv(tmp_path, "Livret A,2026-08-01,1.70\n", header="product,date,rate\n")

    with pytest.raises(ValueError, match="columns"):
        SAVINGS_RATES.read(path)


def test_read_rejects_overlapping_periods(tmp_path: Path) -> None:
    path = _csv(tmp_path, "Livret A,2026-08-01,,1.70,a\nLivret A,2026-08-01,,1.50,b\n")

    with pytest.raises(ValueError, match="overlap"):
        SAVINGS_RATES.read(path)


def test_replace_drops_previous_rows(session: Session, tmp_path: Path) -> None:
    replace_from_csv(
        session, SAVINGS_RATES, _csv(tmp_path, "Livret A,2026-02-01,,1.50,a\n")
    )

    loaded = replace_from_csv(
        session, SAVINGS_RATES, _csv(tmp_path, "LDD Solidaire,2026-08-01,,1.70,b\n")
    )

    assert loaded == 1
    assert [r.product for r in session.exec(select(ReferenceSavingsRate))] == [
        "LDD Solidaire"
    ]


def test_seed_only_fills_empty_tables(session: Session, tmp_path: Path) -> None:
    replace_from_csv(session, SAVINGS_RATES, _csv(tmp_path, "Edited,2026-02-01,,9,a\n"))

    seeded = seed_empty_tables(session, REPO_ROOT / "reference")

    assert "savings_rates" not in seeded
    assert "asset_classes" in seeded
    assert [r.product for r in session.exec(select(ReferenceSavingsRate))] == ["Edited"]
    assert session.exec(select(ReferenceAssetClass)).first() is not None


@pytest.mark.parametrize("name", list(TABLES))
def test_repository_csv_files_are_valid(name: str) -> None:
    TABLES[name].read(REPO_ROOT / "reference" / TABLES[name].filename)


def test_export_round_trips(session: Session, tmp_path: Path) -> None:
    content = HEADER + "Livret A,2026-02-01,,1.500,a\n"
    replace_from_csv(
        session, SAVINGS_RATES, _csv(tmp_path, content.removeprefix(HEADER))
    )

    assert SAVINGS_RATES.export(session) == content

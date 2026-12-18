"""Hand-maintained reference tables kept as CSV files in reference/.

The database is the source of truth once seeded: the admin edits it, and the
CSV files only fill empty tables and receive exports.
"""

import csv
import io
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlmodel import Session, delete, select

from money_tracker_backend.models import (
    AssetClass,
    ContractOwnership,
    Owner,
    ReferenceAssetClass,
    ReferenceLoan,
    ReferenceSavingsRate,
    ReferenceScheduledPayment,
    ReferenceScpiPrice,
)
from money_tracker_backend.models.reference import DatedPeriod
from money_tracker_backend.reference.periods import check_periods


def _optional_date(text: str) -> date | None:
    return date.fromisoformat(text) if text else None


def _optional_decimal(text: str) -> Decimal | None:
    return Decimal(text) if text else None


def _format(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


@dataclass(frozen=True)
class CsvTable:
    name: str
    model: type[DatedPeriod]
    parsers: dict[str, Callable[[str], object]]
    key: Callable[[DatedPeriod], Hashable]

    @property
    def filename(self) -> str:
        return f"{self.name}.csv"

    @property
    def columns(self) -> list[str]:
        return list(self.parsers)

    def read(self, path: Path) -> list[DatedPeriod]:
        with path.open(newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != self.columns:
                raise ValueError(f"{path.name} columns must be {self.columns}")
            rows = [
                self.model(
                    **{
                        column: parse(row[column])
                        for column, parse in self.parsers.items()
                    }
                )
                for row in reader
            ]
        check_periods(rows, self.key, path.name)
        return rows

    def export(self, session: Session) -> str:
        rows = session.exec(
            select(self.model).order_by(self.model.effective_from)
        ).all()
        output = io.StringIO()
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(self.columns)
        for row in rows:
            writer.writerow(_format(getattr(row, column)) for column in self.columns)
        return output.getvalue()


SAVINGS_RATES = CsvTable(
    name="savings_rates",
    model=ReferenceSavingsRate,
    parsers={
        "product": str,
        "effective_from": date.fromisoformat,
        "effective_to": _optional_date,
        "rate_percent": Decimal,
        "source": str,
    },
    key=lambda row: row.product,
)

ASSET_CLASSES = CsvTable(
    name="asset_classes",
    model=ReferenceAssetClass,
    parsers={
        "support": str,
        "effective_from": date.fromisoformat,
        "effective_to": _optional_date,
        "asset_class": AssetClass,
    },
    key=lambda row: row.support,
)

SCPI_PRICES = CsvTable(
    name="scpi_prices",
    model=ReferenceScpiPrice,
    parsers={
        "product": str,
        "effective_from": date.fromisoformat,
        "effective_to": _optional_date,
        "subscription_price": Decimal,
        "withdrawal_price": _optional_decimal,
        "source": str,
    },
    key=lambda row: row.product,
)

TABLES = {table.name: table for table in (SAVINGS_RATES, ASSET_CLASSES, SCPI_PRICES)}

# Personal: never seeded from the repository, only exported for safekeeping
OWNERSHIPS = CsvTable(
    name="ownerships",
    model=ContractOwnership,
    parsers={
        "contract_key": str,
        "owner_id": int,
        "effective_from": date.fromisoformat,
        "effective_to": _optional_date,
        "share_percent": Decimal,
    },
    key=lambda row: (row.contract_key, row.owner_id),
)

SCHEDULED_PAYMENTS = CsvTable(
    name="scheduled_payments",
    model=ReferenceScheduledPayment,
    parsers={
        "contract_key": str,
        "effective_from": date.fromisoformat,
        "effective_to": _optional_date,
        "amount_cents": int,
        "day_of_month": int,
    },
    key=lambda row: row.contract_key,
)

LOANS = CsvTable(
    name="loans",
    model=ReferenceLoan,
    parsers={
        "loan_key": str,
        "label": str,
        "lender": str,
        "effective_from": date.fromisoformat,
        "effective_to": _optional_date,
        "principal_cents": int,
        "annual_rate_percent": Decimal,
        "term_months": int,
        "monthly_payment_cents": int,
        "insurance_monthly_cents": int,
    },
    key=lambda row: row.loan_key,
)

ALL_TABLES = {
    **TABLES,
    LOANS.name: LOANS,
    OWNERSHIPS.name: OWNERSHIPS,
    SCHEDULED_PAYMENTS.name: SCHEDULED_PAYMENTS,
}


def replace_from_csv(session: Session, table: CsvTable, path: Path) -> int:
    rows = table.read(path)
    session.exec(delete(table.model))
    session.add_all(rows)
    session.commit()
    return len(rows)


def seed_empty_tables(session: Session, reference_dir: Path) -> list[str]:
    """Fill the reference tables still empty from their CSV; return their names."""
    seeded = []
    for table in TABLES.values():
        path = reference_dir / table.filename
        if session.exec(select(table.model)).first() is None and path.exists():
            replace_from_csv(session, table, path)
            seeded.append(table.name)
    return seeded


DEFAULT_OWNER_NAME = "Moi"


def ensure_default_owner(session: Session) -> None:
    """Contracts without ownership belong to the default owner, which must exist."""
    if session.exec(select(Owner).where(Owner.is_default)).first() is None:
        session.add(Owner(name=DEFAULT_OWNER_NAME, is_default=True))
        session.commit()

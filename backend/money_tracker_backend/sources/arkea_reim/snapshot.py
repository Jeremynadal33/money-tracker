"""Parse the snapshots saved from the Arkéa REIM API: assets and financial history."""

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from money_tracker_backend.models import FlowKind
from money_tracker_backend.parsing.amounts import euros_to_cents

# Labels of the financial history; an unknown one fails instead of being guessed
OPERATION_KINDS = {
    "Achat de parts nouvelles": FlowKind.PAYMENT,
}


@dataclass(frozen=True)
class Holding:
    product_id: int
    product_code: str
    product_name: str
    property_nature: str
    units: Decimal
    unit_value: Decimal
    value_cents: int


@dataclass(frozen=True)
class Operation:
    product_id: int
    product_name: str
    operation_date: date
    label: str
    kind: FlowKind
    amount_cents: int


@dataclass(frozen=True)
class Snapshot:
    valued_on: date
    holdings: list[Holding]
    operations: list[Operation]


def parse_snapshot(content: str) -> Snapshot:
    snapshot = json.loads(content, parse_float=Decimal)
    holdings = [
        Holding(
            product_id=asset["product_id"],
            product_code=asset["product_code"],
            product_name=asset["product_name"],
            property_nature=asset["property_nature"],
            units=Decimal(asset["nb_unit"]),
            unit_value=Decimal(asset["unit_value"]),
            value_cents=euros_to_cents(asset["total_value"]),
        )
        for asset in snapshot["assets"]["data"]
    ]
    if not holdings:
        raise ValueError("No asset in the snapshot")
    for holding, asset in zip(holdings, snapshot["assets"]["data"], strict=True):
        if abs(holding.units * holding.unit_value * 100 - holding.value_cents) > 1:
            raise ValueError(
                f"{holding.product_name}: {holding.units} units at "
                f"{holding.unit_value} do not give {holding.value_cents} cents"
            )
    operations = [
        Operation(
            product_id=row["product_id"],
            product_name=row["product_name"],
            operation_date=date.fromisoformat(row["date"]),
            label=row["type"],
            kind=_kind(row["type"]),
            amount_cents=euros_to_cents(row["amount"]),
        )
        for row in snapshot["financial_history"]["data"]
    ]
    valued_on = max(
        date.fromisoformat(a["value_date"]) for a in snapshot["assets"]["data"]
    )
    return Snapshot(valued_on=valued_on, holdings=holdings, operations=operations)


def _kind(label: str) -> FlowKind:
    try:
        return OPERATION_KINDS[label]
    except KeyError:
        raise ValueError(f"Unknown financial operation: {label!r}") from None

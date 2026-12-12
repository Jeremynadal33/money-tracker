"""Parse the account snapshots saved from the Mon Petit Placement API."""

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class Position:
    product_name: str
    product_slug: str
    compartment: str
    valued_on: date
    value_cents: int
    invested_cents: int
    repurchased_cents: int
    # Euro funds have no units
    units: Decimal | None
    average_acquisition_price: Decimal | None
    performance_percent: Decimal


@dataclass(frozen=True)
class AccountSnapshot:
    account_id: str
    account_reference: str
    provider: str
    contract_type: str
    management_mode: str
    status: str
    effective_date: date
    valued_on: date
    value_cents: int
    invested_cents: int
    repurchased_cents: int
    gain_cents: int
    performance_percent: Decimal
    annualized_performance_percent: Decimal
    positions: list[Position]


def parse_snapshot(content: str) -> AccountSnapshot:
    snapshot = json.loads(content, parse_float=Decimal)
    account_path = snapshot["account"]
    responses: dict[str, Any] = snapshot["responses"]
    account = responses[account_path]
    capital = responses[f"{account_path}/user_financial_capital"]
    positions = [
        Position(
            product_name=product["product"]["name"],
            product_slug=product["product"]["slug"],
            compartment=product["investmentCompartment"],
            valued_on=_date(product["date"]),
            value_cents=_cents(product["amount"]),
            invested_cents=_cents(product["investedAmount"]),
            repurchased_cents=_cents(product["repurchaseAmount"]),
            units=_optional_decimal(product.get("securityUnits")),
            average_acquisition_price=_optional_decimal(
                product.get("averageAcquisitionAmount")
            ),
            performance_percent=Decimal(product["performance"]),
        )
        for product in responses[f"{account_path}/products_current_values"]
    ]
    result = AccountSnapshot(
        account_id=account["id"],
        account_reference=account["reference"],
        provider=responses[account["provider"]]["name"],
        contract_type=responses[account["providerContractType"]]["name"],
        management_mode=responses[account["managementMode"]]["name"],
        status=account["status"],
        effective_date=_date(account["effectiveDate"]),
        valued_on=_date(capital["lastValuatedAt"]),
        value_cents=_cents(capital["amount"]),
        invested_cents=_cents(capital["totalInvestAmount"]),
        repurchased_cents=_cents(capital["totalRepurchasedAmount"]),
        gain_cents=_cents(capital["gain"]),
        performance_percent=Decimal(capital["performance"]),
        annualized_performance_percent=Decimal(capital["annualizedPerformance"]),
        positions=positions,
    )
    _check_total(result)
    return result


def _check_total(snapshot: AccountSnapshot) -> None:
    total = sum(p.value_cents for p in snapshot.positions)
    if abs(total - snapshot.value_cents) * 2 > len(snapshot.positions):
        raise ValueError(
            f"Positions sum to {total} cents, expected {snapshot.value_cents} cents"
        )


def _cents(amount: Decimal | int) -> int:
    cents = Decimal(amount) * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"Amount has sub-cent precision: {amount}")
    return int(cents)


def _optional_decimal(value: Decimal | int | None) -> Decimal | None:
    return None if value is None else Decimal(value)


def _date(value: str) -> date:
    return datetime.fromisoformat(value).date()

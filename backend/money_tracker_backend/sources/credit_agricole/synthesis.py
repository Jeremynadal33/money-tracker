"""Parse the account summary JSON behind the Crédit Agricole "synthèse" page.

The file is saved by hand from
/bff/api/synthesis/contract/data?code_grande_famille=COMPTES&...
"""

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from money_tracker_backend.parsing.amounts import euros_to_cents

FAMILIES = ("COMPTES", "EPARGNE", "PLACEMENTS")


class UnsupportedDocumentError(ValueError):
    pass


@dataclass(frozen=True)
class Balance:
    family: str
    product_code: str
    product: str
    label: str
    account_number: str
    currency: str
    balance_cents: int
    valued_on: date | None


def parse_synthesis(content: str) -> list[Balance]:
    try:
        synthesis = json.loads(content, parse_float=Decimal)
    except json.JSONDecodeError as error:
        raise UnsupportedDocumentError("Not JSON") from error
    if not isinstance(synthesis, dict) or not any(f in synthesis for f in FAMILIES):
        raise UnsupportedDocumentError("Not a Crédit Agricole account summary")
    balances = [
        Balance(
            family=family,
            product_code=contract["code_produit"],
            product=contract["libelle_produit_commercial"],
            label=contract["libelle"],
            account_number=contract["numero_compte"],
            currency=contract["code_devise"],
            balance_cents=euros_to_cents(contract["solde"]),
            valued_on=_optional_date(contract.get("date_de_valorisation")),
        )
        for family in FAMILIES
        for contract in synthesis.get(family) or []
    ]
    if not balances:
        raise ValueError("No account in the summary")
    return balances


def _optional_date(value: str | None) -> date | None:
    return None if value is None else date.fromisoformat(value)

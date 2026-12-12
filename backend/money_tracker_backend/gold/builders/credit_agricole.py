from collections import defaultdict

from sqlmodel import Session, select

from money_tracker_backend.gold.drafts import ContractDraft, HoldingDraft, SnapshotDraft
from money_tracker_backend.models import Envelope, SilverCreditAgricoleBalance

SOURCE = "credit_agricole"
PROVIDER = "Crédit Agricole"

_ENVELOPES = {
    "Compte de Dépôt": Envelope.CURRENT_ACCOUNT,
    "Plan Epargne en Action": Envelope.PEA,
    "Compte espèce PEA": Envelope.PEA,
    "Compte Titre Ordinaire": Envelope.CTO,
}


def envelope_of(product: str, family: str) -> Envelope:
    if product in _ENVELOPES:
        return _ENVELOPES[product]
    if family == "EPARGNE":
        return Envelope.SAVINGS_ACCOUNT
    if family == "COMPTES":
        return Envelope.CURRENT_ACCOUNT
    return Envelope.CTO


def build(session: Session) -> list[ContractDraft]:
    balances = defaultdict(list)
    for balance in session.exec(select(SilverCreditAgricoleBalance)):
        balances[(balance.account_number, balance.product_code)].append(balance)

    contracts = []
    for (account_number, product_code), rows in sorted(balances.items()):
        by_day = {
            (row.valued_on or row.captured_at.date()): row
            for row in sorted(rows, key=lambda row: row.captured_at)
        }
        latest = max(rows, key=lambda row: row.captured_at)
        contracts.append(
            ContractDraft(
                key=f"{SOURCE}:{account_number}:{product_code}",
                source=SOURCE,
                provider=PROVIDER,
                envelope=envelope_of(latest.product, latest.family),
                label=latest.product,
                opened_on=min(by_day),
                snapshots=[
                    SnapshotDraft(
                        valued_on=day,
                        holdings=[
                            HoldingDraft(
                                support=row.product, value_cents=row.balance_cents
                            )
                        ],
                    )
                    for day, row in by_day.items()
                ],
            )
        )
    return contracts

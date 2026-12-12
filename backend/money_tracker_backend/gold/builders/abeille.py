from collections import defaultdict

from sqlmodel import Session, select

from money_tracker_backend.gold.drafts import ContractDraft, HoldingDraft, SnapshotDraft
from money_tracker_backend.models import (
    Envelope,
    SilverAbeillePosition,
    SilverAbeilleStatement,
)

SOURCE = "abeille"
PROVIDER = "Abeille"


def build(session: Session) -> list[ContractDraft]:
    positions = defaultdict(list)
    for position in session.exec(select(SilverAbeillePosition)):
        positions[position.statement_id].append(position)
    statements = defaultdict(list)
    for statement in session.exec(select(SilverAbeilleStatement)):
        statements[statement.contract_number].append(statement)

    contracts = []
    for number, rows in sorted(statements.items()):
        rows.sort(key=lambda row: row.statement_date)
        latest = rows[-1]
        contracts.append(
            ContractDraft(
                key=f"{SOURCE}:{number}",
                source=SOURCE,
                provider=PROVIDER,
                envelope=Envelope.LIFE_INSURANCE,
                label=latest.contract_name.title(),
                insurer=PROVIDER,
                opened_on=latest.effective_date,
                snapshots=[
                    SnapshotDraft(
                        valued_on=row.statement_date,
                        holdings=[
                            HoldingDraft(
                                support=position.support,
                                value_cents=position.value_cents,
                            )
                            for position in positions[row.id]
                        ],
                        invested_cents=row.net_premiums_cents,
                    )
                    for row in rows
                ],
                # Statements give no payment history: scheduled payments and
                # the gap to the net premiums stand for it
                paid_in_cents=latest.net_premiums_cents,
            )
        )
    return contracts

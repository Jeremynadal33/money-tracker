"""Rebuild the gold tables from silver and the references, in one transaction."""

import logging
from collections.abc import Callable
from datetime import date

from sqlmodel import Session, delete

from money_tracker_backend.gold.builders import (
    abeille,
    alderan,
    arkea_reim,
    credit_agricole,
    inter_gestion,
    mon_petit_placement,
)
from money_tracker_backend.gold.daily import daily_values
from money_tracker_backend.gold.drafts import ContractDraft, HoldingDraft
from money_tracker_backend.gold.flows import (
    PAID_IN_KINDS,
    allocate_to_supports,
    gap_flows,
    scheduled_flows,
)
from money_tracker_backend.gold.references import References
from money_tracker_backend.gold.returns import (
    distribution_return,
    flows_return,
    is_excluded,
    savings_rate_return,
)
from money_tracker_backend.models import (
    AssetClass,
    Envelope,
    GoldCashFlow,
    GoldContract,
    GoldContractReturn,
    GoldContractSnapshot,
    GoldDailyValue,
    GoldHolding,
    GoldIssue,
    ReturnMethod,
    Valuation,
)

UNALLOCATED_SUPPORT = "Non réparti"
BUILDERS: list[Callable[[Session], list[ContractDraft]]] = [
    inter_gestion.build,
    mon_petit_placement.build,
    abeille.build,
    alderan.build,
    arkea_reim.build,
    credit_agricole.build,
]
GOLD_MODELS = [
    GoldDailyValue,
    GoldContractReturn,
    GoldCashFlow,
    GoldHolding,
    GoldContractSnapshot,
    GoldIssue,
    GoldContract,
]

logger = logging.getLogger(__name__)


def rebuild_gold(session: Session, today: date | None = None) -> int:
    """Return the number of contracts built."""
    today = today or date.today()
    references = References.load(session)
    drafts = [draft for build in BUILDERS for draft in build(session)]
    for model in GOLD_MODELS:
        session.exec(delete(model))
    for draft in drafts:
        _ContractBuild(draft, references, today).write(session)
    session.commit()
    logger.info("Gold rebuilt: %d contract(s)", len(drafts))
    return len(drafts)


class _ContractBuild:
    def __init__(self, draft: ContractDraft, references: References, today: date):
        self.draft = draft
        self.references = references
        self.today = today
        self.issues: list[GoldIssue] = []

    def write(self, session: Session) -> None:
        draft = self.draft
        session.add(
            GoldContract(
                key=draft.key,
                source=draft.source,
                provider=draft.provider,
                envelope=draft.envelope,
                label=draft.label,
                insurer=draft.insurer,
                opened_on=draft.opened_on,
                valued_on=draft.valued_on,
            )
        )
        snapshots = []
        for snapshot in draft.snapshots:
            holdings = [
                self._holding(holding, snapshot.valued_on)
                for holding in snapshot.holdings
            ]
            session.add_all(holdings)
            invested = snapshot.invested_cents
            if invested is None and all(h.invested_cents is not None for h in holdings):
                invested = sum(h.invested_cents for h in holdings) if holdings else None
            snapshots.append(
                GoldContractSnapshot(
                    contract_key=draft.key,
                    valued_on=snapshot.valued_on,
                    value_cents=sum(h.value_cents for h in holdings),
                    purchase_value_cents=sum(h.purchase_value_cents for h in holdings),
                    invested_cents=invested,
                )
            )
        session.add_all(snapshots)
        latest = max(snapshots, key=lambda snapshot: snapshot.valued_on)
        latest_holdings = [
            holding
            for holding in session.new
            if isinstance(holding, GoldHolding)
            and holding.contract_key == draft.key
            and holding.valued_on == latest.valued_on
        ]
        flows = self._flows(latest_holdings)
        session.add_all(flows)
        session.add_all(self._returns(latest))
        session.add_all(daily_values(snapshots, self.today))
        self._check_unclassified(latest_holdings)
        session.add_all(self.issues)

    def _holding(self, holding: HoldingDraft, valued_on: date) -> GoldHolding:
        value = holding.value_cents
        purchase = value
        if holding.scpi_shares is not None:
            price = self.references.scpi_price(holding.support, valued_on)
            if price is None:
                self._issue(
                    "missing_scpi_price",
                    f"Pas de prix de part pour {holding.support} au {valued_on}",
                )
            else:
                purchase = round(holding.scpi_shares * price.subscription_price * 100)
                if value is None and price.withdrawal_price is not None:
                    value = round(holding.scpi_shares * price.withdrawal_price * 100)
        if value is None:
            value = holding.invested_cents or 0
            self._issue(
                "missing_value",
                f"Pas de valeur de retrait pour {holding.support} : montant versé repris",
            )
        return GoldHolding(
            contract_key=self.draft.key,
            valued_on=valued_on,
            support=holding.support,
            asset_class=self.references.asset_class(holding.support, valued_on),
            value_cents=value,
            purchase_value_cents=purchase if purchase is not None else value,
            invested_cents=holding.invested_cents,
        )

    def _flows(self, latest_holdings: list[GoldHolding]) -> list[GoldCashFlow]:
        draft = self.draft
        scheduled = self.references.scheduled_payments.get(draft.key, [])
        draft.flows += scheduled_flows(draft, scheduled)
        draft.flows += gap_flows(draft, has_scheduled=bool(scheduled))
        if draft.paid_in_cents is not None:
            paid_in = sum(
                f.amount_cents for f in draft.flows if f.kind in PAID_IN_KINDS
            )
            if paid_in != draft.paid_in_cents:
                self._issue(
                    "reconciliation_gap",
                    f"Les versements connus ({paid_in / 100:.2f} €) dépassent le "
                    f"total versé du relevé ({draft.paid_in_cents / 100:.2f} €)",
                )
        weights = {}
        for holding in latest_holdings:
            if holding.value_cents > 0:
                weights[holding.support] = (
                    weights.get(holding.support, 0) + holding.value_cents
                )
        draft.flows = allocate_to_supports(draft.flows, weights)
        return [
            GoldCashFlow(
                contract_key=draft.key,
                flow_date=flow.flow_date,
                support=flow.support or UNALLOCATED_SUPPORT,
                asset_class=(
                    self.references.asset_class(flow.support, flow.flow_date)
                    if flow.support
                    else AssetClass.UNCLASSIFIED
                ),
                amount_cents=flow.amount_cents,
                kind=flow.kind,
                precision=flow.precision,
                label=flow.label,
            )
            for flow in sorted(draft.flows, key=lambda flow: flow.flow_date)
        ]

    def _returns(self, latest: GoldContractSnapshot) -> list[GoldContractReturn]:
        returns = []
        for valuation in Valuation:
            final = (
                latest.purchase_value_cents
                if valuation == Valuation.PURCHASE
                else latest.value_cents
            )
            rate, method = self._rate(final)
            returns.append(
                GoldContractReturn(
                    contract_key=self.draft.key,
                    valuation=valuation,
                    annual_rate_percent=rate,
                    method=method,
                )
            )
        return returns

    def _rate(self, final_value_cents: int):
        draft = self.draft
        if is_excluded(draft.envelope):
            return None, ReturnMethod.EXCLUDED
        if draft.provider_rate_percent is not None:
            return draft.provider_rate_percent, ReturnMethod.PROVIDER
        if draft.envelope == Envelope.SAVINGS_ACCOUNT:
            rate = savings_rate_return(
                self.references.savings_rates.get(draft.label, []),
                draft.opened_on or draft.valued_on,
                draft.valued_on,
            )
            if rate is None:
                self._issue("missing_savings_rate", f"Pas de taux pour {draft.label}")
                return None, ReturnMethod.UNKNOWN
            return rate, ReturnMethod.REFERENCE_RATE
        if draft.envelope == Envelope.SCPI:
            return distribution_return(draft.flows)
        return flows_return(draft.flows, draft.valued_on, final_value_cents)

    def _check_unclassified(self, holdings: list[GoldHolding]) -> None:
        for holding in holdings:
            if holding.asset_class == AssetClass.UNCLASSIFIED:
                self._issue(
                    "unclassified_support",
                    f"Support sans classe d'actif : {holding.support}",
                )

    def _issue(self, kind: str, message: str) -> None:
        issue = GoldIssue(contract_key=self.draft.key, kind=kind, message=message)
        if all((other.kind, other.message) != (kind, message) for other in self.issues):
            self.issues.append(issue)

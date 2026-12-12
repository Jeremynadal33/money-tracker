from datetime import date

from fastapi.testclient import TestClient
from sqlmodel import Session

from money_tracker_backend.gold.rebuild import rebuild_gold
from money_tracker_backend.models import ContractOwnership, Owner
from tests.gold.test_rebuild import _abeille, _bank, _life_insurance, _scpi


def _populate(db: Session) -> None:
    _scpi(db)
    _life_insurance(db)
    _abeille(db)
    _bank(db)
    db.commit()
    rebuild_gold(db, today=date(2026, 12, 12))


def test_portfolio_requires_a_session(client: TestClient) -> None:
    assert client.get("/api/v1/portfolio/summary").status_code == 401


def test_summary_adds_up_every_contract(logged_in: TestClient, db: Session) -> None:
    _populate(db)

    summary = logged_in.get("/api/v1/portfolio/summary").json()

    assert summary["total_cents"] == 180_000 + 105_000 + 130_000 + 50_000
    assert {g["key"] for g in summary["by_provider"]} == {
        "Inter Gestion",
        "Mon Petit Placement",
        "Abeille",
        "Crédit Agricole",
    }
    assert (
        sum(g["value_cents"] for g in summary["by_asset_class"])
        == (summary["total_cents"])
    )
    assert float(summary["coverage_percent"]) == 100.0


def test_purchase_valuation_changes_the_scpi_value(
    logged_in: TestClient, db: Session
) -> None:
    _populate(db)

    withdrawal = logged_in.get("/api/v1/portfolio/summary").json()["total_cents"]
    purchase = logged_in.get(
        "/api/v1/portfolio/summary", params={"valuation": "purchase"}
    ).json()["total_cents"]

    assert purchase - withdrawal == 220_000 - 180_000


def test_owner_share_scales_the_contract(logged_in: TestClient, db: Session) -> None:
    _populate(db)
    other = Owner(name="Autre")
    db.add(other)
    db.commit()
    for owner_id in (1, other.id):
        db.add(
            ContractOwnership(
                contract_key="abeille:A1",
                owner_id=owner_id,
                share_percent=50,
                effective_from=date(2020, 1, 1),
            )
        )
    db.commit()

    mine = logged_in.get("/api/v1/portfolio/summary", params={"owner": "1"}).json()
    theirs = logged_in.get(
        "/api/v1/portfolio/summary", params={"owner": str(other.id)}
    ).json()

    assert theirs["total_cents"] == 65_000
    assert mine["total_cents"] == 180_000 + 105_000 + 65_000 + 50_000


def test_contributions_are_grouped_by_month(logged_in: TestClient, db: Session) -> None:
    _populate(db)

    months = logged_in.get(
        "/api/v1/portfolio/contributions", params={"group_by": "asset_class"}
    ).json()

    december = next(m for m in months if m["period"] == "2026-12")
    assert december["groups"] == {"equities": 10_000}
    assert december["estimated_cents"] == 10_000


def test_history_is_daily(logged_in: TestClient, db: Session) -> None:
    _populate(db)

    points = logged_in.get(
        "/api/v1/portfolio/history", params={"group_by": "provider"}
    ).json()

    assert points[-1]["day"] == "2026-12-12"
    assert sum(points[-1]["groups"].values()) == points[-1]["value_cents"]


def test_contract_detail_lists_supports_and_flows(
    logged_in: TestClient, db: Session
) -> None:
    _populate(db)

    detail = logged_in.get("/api/v1/contracts/abeille:A1").json()

    assert [h["support"] for h in detail["holdings"]] == ["Fonds A", "Fonds B"]
    assert detail["flows"][0]["precision"] == "scheduled"
    assert logged_in.get("/api/v1/contracts/nope").status_code == 404

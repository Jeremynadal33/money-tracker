from datetime import date
from decimal import Decimal

import pytest

from money_tracker_backend.sources.inter_gestion.subscriptions import (
    SubscriptionLine,
    parse_subscriptions_page,
)
from tests.sources.inter_gestion.fixtures import subscription_row, subscriptions_page


def test_parse_subscriptions_page_reads_every_product_line() -> None:
    page = subscriptions_page(
        [
            subscription_row("40001"),
            subscription_row(
                "40003",
                product="CRISTAL Care",
                savings='<span class="label label-default">Non</span>',
                invested="4 560.00 €",
                shares="30",
                subscribed="24/09/2026",
                enjoyment="01/03/2027",
                with_statement=False,
            ),
        ]
    )

    assert parse_subscriptions_page(page) == [
        SubscriptionLine(
            subscription_number="40001",
            category="SCPI de rendement",
            product="CRISTAL Life",
            holding="Pleine propriété",
            scheduled_savings="Mensuelle",
            invested_cents=1358240,
            shares=Decimal("58.21437"),
            subscription_date=date(2024, 4, 30),
            enjoyment_date=date(2024, 10, 1),
            has_statement=True,
        ),
        SubscriptionLine(
            subscription_number="40003",
            category="SCPI de rendement",
            product="CRISTAL Care",
            holding="Pleine propriété",
            scheduled_savings="Non",
            invested_cents=456000,
            shares=Decimal(30),
            subscription_date=date(2026, 9, 24),
            enjoyment_date=date(2027, 3, 1),
            has_statement=False,
        ),
    ]


def test_parse_subscriptions_page_allows_missing_enjoyment_date() -> None:
    page = subscriptions_page([subscription_row("1", enjoyment="")])

    assert parse_subscriptions_page(page)[0].enjoyment_date is None


def test_parse_subscriptions_page_fails_without_lines() -> None:
    with pytest.raises(ValueError, match="No subscription line"):
        parse_subscriptions_page("<main></main>")


def test_parse_subscriptions_page_fails_on_unexpected_columns() -> None:
    page = subscriptions_page([subscription_row("1")]).replace(
        "<table-td>Pleine propriété</table-td>", ""
    )
    with pytest.raises(ValueError, match="expected 8 cells"):
        parse_subscriptions_page(page)

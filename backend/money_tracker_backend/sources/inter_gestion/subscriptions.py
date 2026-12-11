"""Parse the Inter Gestion "Souscriptions" page: one row per product line."""

import html
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

_PANEL_RE = re.compile(r"<panel-head>(?P<title>.*?)</panel-head>", re.DOTALL)
_ROW_RE = re.compile(
    r"<table-row\b[^>]*window\.location\s*=\s*'/souscriptions/(?P<id>\d+)'[^>]*>"
    r"(?P<body>.*?)</table-row>",
    re.DOTALL,
)
_CELL_RE = re.compile(r"<table-td\b[^>]*>(?P<content>.*?)</table-td>", re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
_SPACES_RE = re.compile(r"\s+")
_COLUMNS = 8


@dataclass(frozen=True)
class SubscriptionLine:
    subscription_number: str
    category: str | None
    product: str
    holding: str
    scheduled_savings: str
    invested_cents: int
    shares: Decimal
    subscription_date: date
    enjoyment_date: date | None
    has_statement: bool


def parse_subscriptions_page(page: str) -> list[SubscriptionLine]:
    panels = [(m.start(), _text(m["title"])) for m in _PANEL_RE.finditer(page)]
    lines = []
    for row in _ROW_RE.finditer(page):
        cells = [m["content"] for m in _CELL_RE.finditer(row["body"])]
        if len(cells) != _COLUMNS:
            raise ValueError(
                f"Subscription {row['id']}: expected {_COLUMNS} cells, got {len(cells)}"
            )
        product, holding, savings, invested, shares, subscribed, enjoyment = (
            _text(cell) for cell in cells[:7]
        )
        lines.append(
            SubscriptionLine(
                subscription_number=row["id"],
                category=next(
                    (title for start, title in reversed(panels) if start < row.start()),
                    None,
                ),
                product=product,
                holding=holding,
                scheduled_savings=savings,
                invested_cents=_dot_decimal_cents(invested),
                shares=_dot_decimal(shares),
                subscription_date=_slash_date(subscribed),
                enjoyment_date=_slash_date(enjoyment) if enjoyment else None,
                has_statement='name="generer_releve_situation"' in cells[7],
            )
        )
    if not lines:
        raise ValueError("No subscription line found in the page")
    return lines


def _text(fragment: str) -> str:
    return _SPACES_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", fragment))).strip()


def _dot_decimal(text: str) -> Decimal:
    """This page uses '13 582.40', unlike the PDFs which use '13 582,40'."""
    try:
        return Decimal(_SPACES_RE.sub("", text.replace("€", "")))
    except InvalidOperation:
        raise ValueError(f"Not a decimal: {text!r}") from None


def _dot_decimal_cents(text: str) -> int:
    cents = _dot_decimal(text) * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"Amount has sub-cent precision: {text!r}")
    return int(cents)


def _slash_date(text: str) -> date:
    return datetime.strptime(text, "%d/%m/%Y").date()

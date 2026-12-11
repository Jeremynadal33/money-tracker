import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

_MONTHS = {
    "janvier": 1, "janv": 1,
    "février": 2, "fevrier": 2, "févr": 2, "fevr": 2,
    "mars": 3,
    "avril": 4, "avr": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7, "juil": 7,
    "août": 8, "aout": 8,
    "septembre": 9, "sept": 9,
    "octobre": 10, "oct": 10,
    "novembre": 11, "nov": 11,
    "décembre": 12, "decembre": 12, "déc": 12, "dec": 12,
}  # fmt: skip

_DATE_RE = re.compile(r"^(\d{1,2})\s+([^\W\d_]+)\.?\s+(\d{4})$")
_SPACES_RE = re.compile(r"\s+")


def parse_french_date(text: str) -> date:
    """Parse '11 décembre 2026' or '30 avr. 2024'."""
    match = _DATE_RE.match(text.strip())
    if not match:
        raise ValueError(f"Not a French date: {text!r}")
    day, month_name, year = match.groups()
    try:
        month = _MONTHS[month_name.lower()]
    except KeyError:
        raise ValueError(f"Unknown French month: {month_name!r}") from None
    return date(int(year), month, int(day))


def parse_slash_date(text: str) -> date:
    """Parse '30/04/2024'."""
    try:
        return datetime.strptime(text.strip(), "%d/%m/%Y").date()
    except ValueError:
        raise ValueError(f"Not a dd/mm/yyyy date: {text!r}") from None


def parse_french_decimal(text: str) -> Decimal:
    """Parse '58,21437' or '11 734,62' (any whitespace as thousands separator)."""
    normalized = _SPACES_RE.sub("", text).replace(",", ".")
    try:
        return Decimal(normalized)
    except InvalidOperation:
        raise ValueError(f"Not a French decimal: {text!r}") from None


def parse_euro_cents(text: str) -> int:
    """Parse '11 734,62 €' into 1173462."""
    amount = parse_french_decimal(text.replace("€", ""))
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"Amount has sub-cent precision: {text!r}")
    return int(cents)

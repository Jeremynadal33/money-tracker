from decimal import Decimal


def euros_to_cents(amount: Decimal | int) -> int:
    """Convert exact euros to cents, refusing sub-cent precision."""
    cents = Decimal(amount) * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"Amount has sub-cent precision: {amount}")
    return int(cents)

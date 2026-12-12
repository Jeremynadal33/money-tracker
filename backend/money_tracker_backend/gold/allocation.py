def split_cents(amount_cents: int, weights: dict[str, int]) -> dict[str, int]:
    """Split an amount in proportion to the weights, the parts summing to it exactly.

    Leftover cents go to the largest remainders (Hamilton's method).
    """
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("weights must have a positive total")
    exact = {key: amount_cents * weight / total for key, weight in weights.items()}
    parts = {key: int(value // 1) for key, value in exact.items()}
    leftover = amount_cents - sum(parts.values())
    by_remainder = sorted(exact, key=lambda key: exact[key] - parts[key], reverse=True)
    for key in by_remainder[:leftover]:
        parts[key] += 1
    return parts

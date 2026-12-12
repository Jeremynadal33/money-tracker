from decimal import Decimal

import pytest

from money_tracker_backend.parsing.amounts import euros_to_cents


def test_euros_to_cents() -> None:
    assert euros_to_cents(Decimal("11734.62")) == 1173462
    assert euros_to_cents(18400) == 1840000
    assert euros_to_cents(Decimal("-0.5")) == -50


def test_euros_to_cents_rejects_sub_cent_precision() -> None:
    with pytest.raises(ValueError, match="sub-cent"):
        euros_to_cents(Decimal("1.005"))

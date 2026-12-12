import pytest

from money_tracker_backend.gold.allocation import split_cents


def test_parts_sum_to_the_amount() -> None:
    parts = split_cents(100, {"a": 1, "b": 1, "c": 1})

    assert sum(parts.values()) == 100
    assert sorted(parts.values()) == [33, 33, 34]


def test_parts_follow_the_weights() -> None:
    assert split_cents(1000, {"a": 3, "b": 1}) == {"a": 750, "b": 250}


def test_weights_must_have_a_positive_total() -> None:
    with pytest.raises(ValueError):
        split_cents(100, {"a": 0})

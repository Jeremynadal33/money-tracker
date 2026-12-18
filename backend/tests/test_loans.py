"""Figures of a fictitious loan: 100 000 € at 4 % over 20 years."""

from datetime import date
from decimal import Decimal

from money_tracker_backend.loans import Schedule, add_months
from money_tracker_backend.models import ReferenceLoan


def _loan(**overrides) -> ReferenceLoan:
    values = {
        "loan_key": "scpi",
        "label": "Crédit SCPI",
        "lender": "Banque",
        "effective_from": date(2026, 9, 15),
        "principal_cents": 10_000_000,
        "annual_rate_percent": Decimal("4.00"),
        "term_months": 240,
        "monthly_payment_cents": 60_598,
    }
    return ReferenceLoan(**{**values, **overrides})


def test_schedule_matches_the_offer() -> None:
    schedule = Schedule(_loan())

    assert len(schedule.installments) == 240
    assert schedule.installments[-1].payment_cents == 60_599
    assert sum(item.payment_cents for item in schedule.installments) == 14_543_521
    assert schedule.installments[-1].balance_cents == 0


def test_balance_is_the_principal_until_the_first_installment() -> None:
    schedule = Schedule(_loan())

    assert schedule.balance_on(date(2026, 9, 15)) == 10_000_000
    assert schedule.balance_on(date(2026, 10, 14)) == 10_000_000


def test_balance_is_zero_before_the_funds_are_released() -> None:
    assert Schedule(_loan()).balance_on(date(2026, 9, 14)) == 0


def test_first_installment_splits_interest_and_principal() -> None:
    first = Schedule(_loan()).installments[0]

    assert first.due_on == date(2026, 10, 15)
    assert first.interest_cents == 33_333
    assert first.principal_cents == 60_598 - 33_333
    assert Schedule(_loan()).balance_on(date(2026, 10, 15)) == first.balance_cents


def test_next_installment_and_remaining_interest() -> None:
    schedule = Schedule(_loan())
    today = date(2026, 12, 18)

    assert schedule.paid_count(today) == 3
    assert schedule.next_installment(today).number == 4
    assert schedule.remaining_interest_cents(today) < schedule.total_interest_cents
    assert schedule.end_on == date(2046, 9, 15)


def test_insurance_is_paid_on_top_without_changing_the_balance() -> None:
    plain = Schedule(_loan())
    insured = Schedule(_loan(insurance_monthly_cents=3_000))

    assert insured.installments[0].insurance_cents == 3_000
    assert insured.balance_on(date(2030, 1, 1)) == plain.balance_on(date(2030, 1, 1))


def test_add_months_clamps_to_month_end() -> None:
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)


def test_prepayment_shortens_the_loan_and_saves_interest() -> None:
    from money_tracker_backend.loans import prepay

    schedule = Schedule(_loan())
    today = date(2026, 12, 18)

    result = prepay(schedule, today, 2_000_000)

    assert result.balance_after_cents == result.balance_before_cents - 2_000_000
    assert result.months_saved > 0
    assert result.interest_saved_cents > 0
    assert result.penalty_cents == 20_000
    assert result.net_saving_cents == result.interest_saved_cents - 20_000


def test_small_prepayment_has_no_penalty() -> None:
    from money_tracker_backend.loans import prepay

    result = prepay(Schedule(_loan()), date(2026, 12, 18), 1_000_000)

    assert result.penalty_cents == 0


def test_penalty_is_halved_in_the_last_year() -> None:
    from money_tracker_backend.loans import prepay

    schedule = Schedule(
        _loan(
            principal_cents=100_000_000, term_months=24, monthly_payment_cents=4_400_000
        )
    )

    result = prepay(schedule, date(2027, 11, 20), 20_000_000)

    assert result.penalty_cents == min(100_000, result.interest_saved_cents)
    assert result.penalty_cents > 0


def test_full_repayment_ends_the_loan() -> None:
    from money_tracker_backend.loans import prepay

    schedule = Schedule(_loan())
    today = date(2026, 12, 18)

    result = prepay(schedule, today, schedule.balance_on(today))

    assert result.new_end_on is None
    assert result.balance_after_cents == 0
    assert result.months_saved == len(schedule.installments) - schedule.paid_count(
        today
    )


def test_prepayment_beyond_the_balance_is_refused() -> None:
    import pytest

    from money_tracker_backend.loans import prepay

    with pytest.raises(ValueError):
        prepay(Schedule(_loan()), date(2026, 12, 18), 99_999_999)

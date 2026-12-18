"""Amortization of a fixed-rate loan, computed from its terms.

Interest of each month is the balance times the yearly rate over twelve,
rounded to the cent. The last installment pays what is left.
"""

from bisect import bisect_right
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from money_tracker_backend.models import ReferenceLoan

_TWELVE_HUNDRED = Decimal(1200)


@dataclass(frozen=True)
class Installment:
    number: int
    due_on: date
    payment_cents: int
    interest_cents: int
    principal_cents: int
    insurance_cents: int
    balance_cents: int


def add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def monthly_interest(balance_cents: int, annual_rate_percent: Decimal) -> int:
    interest = Decimal(balance_cents) * annual_rate_percent / _TWELVE_HUNDRED
    return int(interest.to_integral_value(ROUND_HALF_UP))


class Schedule:
    def __init__(self, loan: ReferenceLoan) -> None:
        self.loan = loan
        self.installments = self._build()
        self._due_dates = [item.due_on for item in self.installments]

    def _build(self) -> list[Installment]:
        loan = self.loan
        balance = loan.principal_cents
        installments = []
        for number in range(1, loan.term_months + 1):
            interest = monthly_interest(balance, loan.annual_rate_percent)
            last = number == loan.term_months
            payment = balance + interest if last else loan.monthly_payment_cents
            principal = min(payment - interest, balance)
            balance -= principal
            installments.append(
                Installment(
                    number=number,
                    due_on=add_months(loan.effective_from, number),
                    payment_cents=principal + interest,
                    interest_cents=interest,
                    principal_cents=principal,
                    insurance_cents=loan.insurance_monthly_cents,
                    balance_cents=balance,
                )
            )
            if balance == 0:
                break
        return installments

    @property
    def end_on(self) -> date:
        return self.installments[-1].due_on

    @property
    def total_interest_cents(self) -> int:
        return sum(item.interest_cents for item in self.installments)

    def paid_count(self, on: date) -> int:
        return bisect_right(self._due_dates, on)

    def balance_on(self, on: date) -> int:
        """Capital still owed on a day, 0 before the funds were released."""
        if on < self.loan.effective_from:
            return 0
        paid = self.paid_count(on)
        return (
            self.installments[paid - 1].balance_cents
            if paid
            else self.loan.principal_cents
        )

    def remaining_interest_cents(self, on: date) -> int:
        return sum(
            item.interest_cents for item in self.installments[self.paid_count(on) :]
        )

    def next_installment(self, on: date) -> Installment | None:
        paid = self.paid_count(on)
        return self.installments[paid] if paid < len(self.installments) else None


# Early repayment terms of the CFCAL offer (art. 5.3): above 10 000 EUR repaid
# within 12 months, an indemnity of 1 % (0,5 % in the last year of the loan),
# never more than the interest saved. Installments stay the same, so the loan
# ends sooner. Other repayments of the same 12 months are not tracked.
PENALTY_THRESHOLD_CENTS = 1_000_000
PENALTY_RATE_PERCENT = Decimal(1)
PENALTY_RATE_LAST_YEAR_PERCENT = Decimal("0.5")


@dataclass(frozen=True)
class Prepayment:
    amount_cents: int
    on: date
    balance_before_cents: int
    balance_after_cents: int
    new_end_on: date | None
    months_saved: int
    interest_saved_cents: int
    penalty_cents: int

    @property
    def net_saving_cents(self) -> int:
        return self.interest_saved_cents - self.penalty_cents


def prepay(schedule: Schedule, on: date, amount_cents: int) -> Prepayment:
    balance = schedule.balance_on(on)
    if not 0 < amount_cents <= balance:
        raise ValueError("The repayment must be positive and at most the balance")
    paid = schedule.paid_count(on)
    old_months = len(schedule.installments) - paid
    old_interest = schedule.remaining_interest_cents(on)

    remaining = balance - amount_cents
    new_months = 0
    new_interest = 0
    while remaining > 0:
        interest = monthly_interest(remaining, schedule.loan.annual_rate_percent)
        payment = min(schedule.loan.monthly_payment_cents, remaining + interest)
        remaining -= payment - interest
        new_interest += interest
        new_months += 1

    interest_saved = old_interest - new_interest
    penalty = 0
    if amount_cents > PENALTY_THRESHOLD_CENTS:
        rate = (
            PENALTY_RATE_PERCENT if old_months > 12 else PENALTY_RATE_LAST_YEAR_PERCENT
        )
        due = int((Decimal(amount_cents) * rate / 100).to_integral_value(ROUND_HALF_UP))
        penalty = min(due, interest_saved)
    return Prepayment(
        amount_cents=amount_cents,
        on=on,
        balance_before_cents=balance,
        balance_after_cents=balance - amount_cents,
        new_end_on=add_months(on, new_months) if new_months else None,
        months_saved=old_months - new_months,
        interest_saved_cents=interest_saved,
        penalty_cents=penalty,
    )

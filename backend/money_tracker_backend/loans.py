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

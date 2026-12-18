"""Amortization of a fixed-rate loan, computed from its terms.

Interest of each month is the balance times the yearly rate over twelve,
rounded to the cent. The last installment pays what is left.
"""

from bisect import bisect_right
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from enum import StrEnum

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


# Early repayment terms of the CFCAL offer (art. 5.3): when more than 10 000 EUR
# are repaid within 12 months, an indemnity of 1 % (0,5 % in the last year of
# the loan) may be asked on the repayment, never more than the interest saved.
PENALTY_THRESHOLD_CENTS = 1_000_000
PENALTY_RATE_PERCENT = Decimal(1)
PENALTY_RATE_LAST_YEAR_PERCENT = Decimal("0.5")


class PrepaymentMode(StrEnum):
    """What a partial repayment lowers: the duration (installment kept) or the installment."""

    DURATION = "duration"
    PAYMENT = "payment"


@dataclass(frozen=True)
class PrepaymentRequest:
    on: date
    amount_cents: int
    mode: PrepaymentMode


@dataclass(frozen=True)
class AppliedPrepayment:
    request: PrepaymentRequest
    balance_before_cents: int
    balance_after_cents: int
    monthly_payment_cents: int
    remaining_months: int
    penalty_cents: int


@dataclass(frozen=True)
class Simulation:
    applied: list[AppliedPrepayment]
    installments: list[Installment]
    months_saved: int
    interest_saved_cents: int
    penalty_cents: int

    @property
    def end_on(self) -> date | None:
        return self.installments[-1].due_on if self.installments else None

    @property
    def net_saving_cents(self) -> int:
        return self.interest_saved_cents - self.penalty_cents


def annuity(balance_cents: int, annual_rate_percent: Decimal, months: int) -> int:
    """Constant installment clearing the balance in the given months, rounded up."""
    rate = annual_rate_percent / _TWELVE_HUNDRED
    if rate == 0:
        raw = Decimal(balance_cents) / months
    else:
        raw = Decimal(balance_cents) * rate / (1 - (1 + rate) ** -months)
    return int(raw.to_integral_value(ROUND_CEILING))


def _clears(balance_cents: int, interest_cents: int, payment_cents: int) -> bool:
    """The last installment may exceed the usual one by up to 1 %: it absorbs the rounding."""
    return balance_cents + interest_cents <= payment_cents + payment_cents // 100


def months_to_clear(
    balance_cents: int, annual_rate_percent: Decimal, payment_cents: int
) -> int:
    months = 0
    while balance_cents > 0:
        interest = monthly_interest(balance_cents, annual_rate_percent)
        if payment_cents <= interest:
            raise ValueError("The installment does not cover the interest")
        paid = (
            balance_cents + interest
            if _clears(balance_cents, interest, payment_cents)
            else payment_cents
        )
        balance_cents -= paid - interest
        months += 1
    return months


def simulate(schedule: Schedule, requests: list[PrepaymentRequest]) -> Simulation:
    """Replays the loan with partial repayments, applied after the installments due that day."""
    loan = schedule.loan
    rate = loan.annual_rate_percent
    pending = sorted(requests, key=lambda request: request.on)
    if pending and pending[0].on < loan.effective_from:
        raise ValueError("A repayment cannot precede the release of the funds")

    balance = loan.principal_cents
    payment = loan.monthly_payment_cents
    installments: list[Installment] = []
    applied: list[AppliedPrepayment] = []
    repaid: list[tuple[date, int]] = []

    def apply(request: PrepaymentRequest) -> None:
        nonlocal balance, payment
        if not 0 < request.amount_cents <= balance:
            raise ValueError("A repayment must be positive and at most the balance")
        months_before = months_to_clear(balance, rate, payment)
        balance_before = balance
        balance -= request.amount_cents
        window_start = add_months(request.on, -12)
        in_window = request.amount_cents + sum(
            amount for day, amount in repaid if day > window_start
        )
        repaid.append((request.on, request.amount_cents))
        penalty = 0
        if in_window > PENALTY_THRESHOLD_CENTS:
            percent = (
                PENALTY_RATE_PERCENT
                if months_before > 12
                else PENALTY_RATE_LAST_YEAR_PERCENT
            )
            penalty = int(
                (Decimal(request.amount_cents) * percent / 100).to_integral_value(
                    ROUND_HALF_UP
                )
            )
        if balance > 0 and request.mode == PrepaymentMode.PAYMENT:
            payment = annuity(balance, rate, months_before)
        applied.append(
            AppliedPrepayment(
                request=request,
                balance_before_cents=balance_before,
                balance_after_cents=balance,
                monthly_payment_cents=payment,
                remaining_months=months_to_clear(balance, rate, payment)
                if balance
                else 0,
                penalty_cents=penalty,
            )
        )

    number = 0
    while balance > 0:
        number += 1
        due_on = add_months(loan.effective_from, number)
        while pending and pending[0].on < due_on:
            apply(pending.pop(0))
        if balance == 0:
            break
        interest = monthly_interest(balance, rate)
        if payment <= interest:
            raise ValueError("The installment does not cover the interest")
        paid = balance + interest if _clears(balance, interest, payment) else payment
        balance -= paid - interest
        installments.append(
            Installment(
                number=number,
                due_on=due_on,
                payment_cents=paid,
                interest_cents=interest,
                principal_cents=paid - interest,
                insurance_cents=loan.insurance_monthly_cents,
                balance_cents=balance,
            )
        )
    if pending:
        raise ValueError("A repayment comes after the end of the loan")

    interest_saved = schedule.total_interest_cents - sum(
        item.interest_cents for item in installments
    )
    penalty = min(sum(item.penalty_cents for item in applied), max(interest_saved, 0))
    return Simulation(
        applied=applied,
        installments=installments,
        months_saved=len(schedule.installments) - len(installments),
        interest_saved_cents=interest_saved,
        penalty_cents=penalty,
    )

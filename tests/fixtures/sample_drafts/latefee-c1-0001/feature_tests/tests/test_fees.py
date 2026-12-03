from datetime import date, timedelta

import pytest

from library.fees import calculate_late_fee
from library.models import Book, Loan, Member

BORROWED = date(2026, 1, 1)
DUE = date(2026, 1, 15)


def loan_for(tier="standard"):
    return Loan(Member("m1", "Asha", tier=tier), Book("1", "Dune", "Frank Herbert"), BORROWED, DUE)


def late(days):
    return DUE + timedelta(days=days)


def test_on_time_and_on_due_date_is_free():
    assert calculate_late_fee(loan_for(), late(-3)) == 0
    assert calculate_late_fee(loan_for(), DUE) == 0


def test_same_day_return_is_valid():
    assert calculate_late_fee(loan_for(), BORROWED) == 0


@pytest.mark.parametrize("days, fee", [(1, 5), (6, 30), (39, 195), (40, 200), (100, 200)])
def test_standard_member_fee_and_cap(days, fee):
    assert calculate_late_fee(loan_for(), late(days)) == fee


@pytest.mark.parametrize("days, fee", [(1, 0), (3, 0), (4, 5), (6, 15), (100, 200)])
def test_premium_member_free_days(days, fee):
    assert calculate_late_fee(loan_for("premium"), late(days)) == fee


def test_return_before_borrow_raises():
    with pytest.raises(ValueError):
        calculate_late_fee(loan_for(), BORROWED - timedelta(days=1))

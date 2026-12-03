from datetime import date

import pytest

from library.loans import LOAN_DAYS, LoanError, borrow, max_loans, return_book
from library.models import Book, Member


def make_book(copies=1):
    return Book(isbn="111", title="Dune", author="Frank Herbert", copies=copies)


def test_borrow_sets_due_date_and_decrements_copies():
    m = Member("m1", "Asha")
    b = make_book(copies=2)
    loan = borrow(m, b, date(2026, 1, 1), [])
    assert (loan.due_date - loan.borrowed_on).days == LOAN_DAYS
    assert b.copies == 1


def test_borrow_without_copies_fails():
    with pytest.raises(LoanError):
        borrow(Member("m1", "Asha"), make_book(copies=0), date(2026, 1, 1), [])


def test_loan_limits_by_tier():
    assert max_loans(Member("m1", "Asha")) == 5
    assert max_loans(Member("m2", "Ravi", tier="premium")) == 10


def test_borrow_respects_loan_limit():
    m = Member("m1", "Asha")
    loans = [borrow(m, make_book(), date(2026, 1, 1), []) for _ in range(5)]
    with pytest.raises(LoanError):
        borrow(m, make_book(), date(2026, 1, 2), loans)


def test_return_book_restores_copy_and_blocks_double_return():
    b = make_book()
    loan = borrow(Member("m1", "Asha"), b, date(2026, 1, 1), [])
    return_book(loan, date(2026, 1, 5))
    assert b.copies == 1
    with pytest.raises(LoanError):
        return_book(loan, date(2026, 1, 6))

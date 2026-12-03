from __future__ import annotations

from datetime import date, timedelta

from .models import Book, Loan, Member

LOAN_DAYS = 14


class LoanError(Exception):
    """Raised when a loan operation is not allowed."""


def max_loans(member: Member) -> int:
    return 10 if member.tier == "premium" else 5


def borrow(member: Member, book: Book, on: date, active_loans: list[Loan]) -> Loan:
    if book.copies <= 0:
        raise LoanError("no copies available")
    open_loans = [
        loan for loan in active_loans
        if loan.member.member_id == member.member_id and loan.returned_on is None
    ]
    if len(open_loans) >= max_loans(member):
        raise LoanError("loan limit reached")
    book.copies -= 1
    return Loan(member=member, book=book, borrowed_on=on, due_date=on + timedelta(days=LOAN_DAYS))


def return_book(loan: Loan, on: date) -> Loan:
    if loan.returned_on is not None:
        raise LoanError("already returned")
    loan.returned_on = on
    loan.book.copies += 1
    return loan

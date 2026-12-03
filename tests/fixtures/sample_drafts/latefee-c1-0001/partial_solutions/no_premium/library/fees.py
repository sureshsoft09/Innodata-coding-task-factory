from __future__ import annotations

from datetime import date

from .models import Loan


def calculate_late_fee(loan: Loan, returned_on: date) -> int:
    # Partial solution: ignores the premium free days.
    if returned_on < loan.borrowed_on:
        raise ValueError("returned_on is before borrowed_on")
    days_late = (returned_on - loan.due_date).days
    if days_late <= 0:
        return 0
    return min(days_late * 5, 200)

from __future__ import annotations

from datetime import date

from .models import Loan


def calculate_late_fee(loan: Loan, returned_on: date) -> int:
    # Partial solution: forgets the fee cap.
    if returned_on < loan.borrowed_on:
        raise ValueError("returned_on is before borrowed_on")
    days_late = (returned_on - loan.due_date).days
    if days_late <= 0:
        return 0
    if loan.member.tier == "premium":
        days_late = max(0, days_late - 3)
    return days_late * 5

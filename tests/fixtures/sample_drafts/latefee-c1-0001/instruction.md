# Late fee calculation for returned books

## Context
The library package records loans in `library/loans.py` and `library/models.py`.
Returning a book currently has no fee logic.

## Required behaviour
1. Add a function `calculate_late_fee(loan, returned_on) -> int` in a new module `library/fees.py`.
   `loan` is a `library.models.Loan`; `returned_on` is a `datetime.date`.
2. The fee is 5 per full day after `loan.due_date`.
3. Returning on or before `loan.due_date` costs 0.
4. The fee is capped at 200.
5. Members whose `tier` is `"premium"` get the first 3 late days free
   (the cap still applies to the remaining days).
6. If `returned_on` is earlier than `loan.borrowed_on`, raise `ValueError`.
   Returning on the same day the book was borrowed is valid.

## Examples
- Standard member, 6 days late -> 30
- Premium member, 6 days late -> 15
- Standard member, 100 days late -> 200

## Out of scope
Payment processing, notifications, and changes to `return_book`.

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class Member:
    member_id: str
    name: str
    tier: str = "standard"  # "standard" or "premium"


@dataclass
class Book:
    isbn: str
    title: str
    author: str
    copies: int = 1


@dataclass
class Loan:
    member: Member
    book: Book
    borrowed_on: date
    due_date: date
    returned_on: date | None = None

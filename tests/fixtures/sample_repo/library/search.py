from __future__ import annotations

from .models import Book


def search_books(books: list[Book], query: str) -> list[Book]:
    """Case-insensitive substring search on title or author, sorted by title then ISBN."""
    q = query.strip().lower()
    if not q:
        return []
    hits = [b for b in books if q in b.title.lower() or q in b.author.lower()]
    return sorted(hits, key=lambda b: (b.title.lower(), b.isbn))

from library.models import Book
from library.search import search_books

BOOKS = [
    Book("3", "dune messiah", "Frank Herbert"),
    Book("1", "Dune", "Frank Herbert"),
    Book("2", "Emma", "Jane Austen"),
    Book("4", "Dune", "Someone Else"),
]


def test_empty_or_blank_query_returns_nothing():
    assert search_books(BOOKS, "") == []
    assert search_books(BOOKS, "   ") == []


def test_title_match_is_case_insensitive_and_sorted():
    result = search_books(BOOKS, "DUNE")
    assert [b.isbn for b in result] == ["1", "4", "3"]


def test_author_match():
    assert [b.isbn for b in search_books(BOOKS, "austen")] == ["2"]


def test_query_is_trimmed():
    assert [b.isbn for b in search_books(BOOKS, "  emma ")] == ["2"]


def test_no_match():
    assert search_books(BOOKS, "tolkien") == []

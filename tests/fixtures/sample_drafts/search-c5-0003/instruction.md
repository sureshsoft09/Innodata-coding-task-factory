# Book search by title or author

## Required behaviour
1. Add `search_books(books, query) -> list[Book]` in a new module `library/search.py`.
2. An empty or whitespace-only query returns an empty list.
3. Leading and trailing whitespace in the query is ignored.
4. A book matches if the query is a case-insensitive substring of its `title` or its `author`.
5. Results are sorted by title (case-insensitive), then by `isbn`.

## Example
Books `Dune (isbn 1)`, `Dune (isbn 4)`, `dune messiah (isbn 3)`; query `"DUNE"` returns isbns `1, 4, 3`.

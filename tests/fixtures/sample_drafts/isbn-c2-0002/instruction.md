# ISBN-10 checksum validation

## Required behaviour
1. Add `is_valid_isbn10(isbn: str) -> bool` in a new module `library/isbn.py`.
2. Hyphens are ignored.
3. After removing hyphens the value must have exactly 10 characters.
4. The first 9 characters must be digits; the last may be a digit or `X`/`x` (value 10).
5. The weighted sum (first character x 10, second x 9, ..., last x 1) must be divisible by 11.

## Examples
- `0-306-40615-2` -> True
- `0-306-40615-3` -> False
- `0-8044-2957-X` -> True

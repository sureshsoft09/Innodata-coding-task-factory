from __future__ import annotations


def is_valid_isbn10(isbn: str) -> bool:
    chars = isbn.replace("-", "").upper()
    if len(chars) != 10:
        return False
    total = 0
    for i, ch in enumerate(chars):
        if ch == "X" and i == 9:
            value = 10
        elif ch.isdigit():
            value = int(ch)
        else:
            return False
        total += value * (10 - i)
    return total % 11 == 0

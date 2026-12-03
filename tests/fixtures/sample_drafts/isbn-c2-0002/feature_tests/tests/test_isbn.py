from library.isbn import is_valid_isbn10

# Deliberately weak: only happy-path checks. The validation gates should reject this task.


def test_valid_isbn():
    assert is_valid_isbn10("0-306-40615-2")


def test_too_short():
    assert not is_valid_isbn10("123")

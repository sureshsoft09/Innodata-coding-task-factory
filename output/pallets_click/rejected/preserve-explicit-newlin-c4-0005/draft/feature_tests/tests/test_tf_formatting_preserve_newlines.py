import pytest
from click.formatting import wrap_text


def test_preserve_newlines_default():
    # Default behavior: single-newline content is preserved if it fits within the width,
    # but initial_indent is only applied to the first line because it's treated as one paragraph.
    text = "Item 1\nItem 2\nItem 3"
    expected_false = "* Item 1\nItem 2\nItem 3"
    assert wrap_text(text, width=78, initial_indent="* ") == expected_false
    assert wrap_text(text, width=78, initial_indent="* ", preserve_newlines=False) == expected_false


def test_preserve_newlines_short_lines():
    text = "Item 1\nItem 2\nItem 3"
    assert wrap_text(text, width=78, preserve_newlines=True) == "Item 1\nItem 2\nItem 3"


def test_preserve_newlines_long_lines():
    text = "Header\nThis is a long description that wraps across lines."
    expected = "Header\nThis is a long\ndescription that\nwraps across lines."
    assert wrap_text(text, width=20, preserve_newlines=True) == expected


def test_preserve_newlines_consecutive_newlines():
    text = "First\n\nSecond"
    assert wrap_text(text, width=78, preserve_newlines=True) == "First\n\nSecond"


def test_preserve_newlines_leading_trailing_newlines():
    text = "\nFirst\nSecond\n"
    assert wrap_text(text, width=78, preserve_newlines=True) == "\nFirst\nSecond\n"


def test_preserve_newlines_with_indent():
    text = "Header\nThis is a long description that wraps across lines."
    expected = "  Header\n  This is a long\n  description that\n  wraps across\n  lines."
    assert wrap_text(text, width=20, initial_indent="  ", subsequent_indent="  ", preserve_newlines=True) == expected


def test_preserve_newlines_with_different_indents():
    text = "Header\nThis is a long description that wraps across lines."
    expected = "* Header\n* This is a long\n  description that\n  wraps across\n  lines."
    assert wrap_text(text, width=20, initial_indent="* ", subsequent_indent="  ", preserve_newlines=True) == expected


def test_preserve_newlines_tabs_expanded():
    text = "Item\t1\nItem\t2"
    # expandtabs() defaults to 8 spaces
    expected = "Item    1\nItem    2"
    assert wrap_text(text, width=78, preserve_newlines=True) == expected


def test_preserve_newlines_empty_string():
    assert wrap_text("", width=78, preserve_newlines=True) == ""


def test_preserve_newlines_only_newlines():
    assert wrap_text("\n\n\n", width=78, preserve_newlines=True) == "\n\n\n"

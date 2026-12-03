# Preserve explicit newlines when wrapping text

## Context
`src/click/formatting.py` contains `wrap_text`, which formats and wraps text strings according to width constraints and indentations.

## Required behaviour
1. Add a `preserve_newlines` parameter to `wrap_text` with a default value of `False`.
2. When `preserve_newlines` is `False`, preserve existing behaviour of `wrap_text` unchanged.
3. When `preserve_newlines` is `True`, split the input text (after expanding tabs via `text.expandtabs()`) by the newline character `"\n"` before wrapping.
4. When `preserve_newlines` is `True`, wrap each resulting line segment individually to the specified `width` using the wrapper configured with `initial_indent` and `subsequent_indent`.
5. Empty lines resulting from the split (e.g. consecutive `"\n"` or leading/trailing `"\n"`) must produce empty lines in the output rather than being collapsed.
6. Join the individually wrapped line segments with `"\n"` to produce the final string, ensuring manual line breaks in the input are retained.

## Interfaces
- Function signature in `src/click/formatting.py`:
  ```python
  def wrap_text(
      text: str,
      width: int = 78,
      initial_indent: str = "",
      subsequent_indent: str = "",
      preserve_paragraphs: bool = False,
      preserve_newlines: bool = False,
  ) -> str:
  ```

## Examples
- Input with short explicit lines:
  ```python
  wrap_text("Item 1\nItem 2\nItem 3", width=78, preserve_newlines=True)
  # Output:
  # "Item 1\nItem 2\nItem 3"
  ```

- Input with an explicit newline and a line exceeding width:
  ```python
  wrap_text("Header\nThis is a long description that wraps across lines.", width=20, preserve_newlines=True)
  # Output:
  # "Header\nThis is a long\ndescription that\nwraps across lines."
  ```

- Consecutive newlines preserving blank lines:
  ```python
  wrap_text("First\n\nSecond", width=78, preserve_newlines=True)
  # Output:
  # "First\n\nSecond"
  ```

- Default behaviour (`preserve_newlines=False`) continues to preserve existing behaviour:
  ```python
  wrap_text("Item 1\nItem 2\nItem 3", width=78, preserve_newlines=False)
  # Output:
  # "Item 1\nItem 2\nItem 3"
  ```

## Out of scope
- Modifying `HelpFormatter` methods (`write_text`, `write_dl`, etc.) to pass `preserve_newlines`.
- Handling alternative newline characters such as `"\r\n"` or `"\r"` differently from splitting by `"\n"`.
- Combining `preserve_paragraphs=True` with `preserve_newlines=True`.

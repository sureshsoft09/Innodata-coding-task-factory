# Support unambiguous partial matches in Choice

## Context
`src/click/types.py` defines the `Choice` parameter type, which validates and converts input strings against a fixed collection of accepted choices. Currently, `Choice.convert` only accepts exact matches against normalized choices.

## Required behaviour
1. `Choice.__init__` must accept a new boolean parameter `partial_match`, defaulting to `False`.
2. Store `partial_match` as an attribute `self.partial_match` on the `Choice` instance.
3. In `Choice.convert(value, param, ctx)`:
   - Check for an exact match first using normalized values via `self.normalize_choice`. If an exact match is found, return the matching original choice immediately, regardless of `self.partial_match`.
   - If no exact match is found and `self.partial_match` is `True`:
     - Normalize `value` using `self.normalize_choice(choice=value, ctx=ctx)`.
     - Find all choices whose normalized form starts with the normalized `value` (using `str.startswith`), preserving the order in which choices were defined.
     - If exactly one choice matches, return that choice.
     - If multiple choices match, call `self.fail(f"'{value}' is ambiguous. Possible matches: {matches}", param=param, ctx=ctx)`, where `{matches}` is a comma-and-space separated string (`", ".join(str(m) for m in matches)`) of the matching choices.
     - If no choices match (0 matches), proceed to the existing invalid choice error handling via `self.fail(self.get_invalid_choice_message(value=value, ctx=ctx), param=param, ctx=ctx)`.
   - If no exact match is found and `self.partial_match` is `False`, maintain existing behavior: raise the invalid choice error via `self.fail`.
4. When `self.case_sensitive` is `False`, prefix matching must respect case insensitivity via `normalize_choice`.

## Interfaces
- `click.Choice` (`src/click/types.py`):
  ```python
  class Choice(ParamType[_ValueT_co], t.Generic[_ValueT_co]):
      partial_match: bool

      def __init__(
          self,
          choices: cabc.Iterable[_ValueT_co],
          case_sensitive: bool = True,
          partial_match: bool = False,
      ) -> None: ...

      def convert(
          self,
          value: t.Any,
          param: Parameter | None,
          ctx: Context | None,
      ) -> _ValueT_co: ...
  ```
- Error type: `self.fail(...)` raises `click.exceptions.BadParameter`.
- Error message for ambiguity: `"'{value}' is ambiguous. Possible matches: {matches}"`

## Examples
- **Exact match with partial matching enabled**:
  `Choice(["cat", "caterpillar"], partial_match=True).convert("cat", None, None)` returns `"cat"`.
- **Unique prefix match**:
  `Choice(["cat", "dog"], partial_match=True).convert("c", None, None)` returns `"cat"`.
- **Case-insensitive unique prefix match**:
  `Choice(["Apple", "Banana"], case_sensitive=False, partial_match=True).convert("app", None, None)` returns `"Apple"`.
- **Ambiguous prefix match**:
  `Choice(["cat", "caterpillar"], partial_match=True).convert("ca", None, None)` calls `self.fail("'ca' is ambiguous. Possible matches: cat, caterpillar", None, None)` and raises `BadParameter`.
- **No prefix match**:
  `Choice(["cat", "dog"], partial_match=True).convert("z", None, None)` raises standard `BadParameter` with message `'z' is not one of 'cat', 'dog'.`
- **Partial match disabled (default)**:
  `Choice(["cat", "dog"]).convert("ca", None, None)` raises standard `BadParameter` with message `'ca' is not one of 'cat', 'dog'.`

## Out of scope
- Modifying `Choice.shell_complete`.
- Modifying `Choice.get_metavar` or `Choice.get_missing_message`.
- Implementing partial matching in any other `ParamType` subclass.

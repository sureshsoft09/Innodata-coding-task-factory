# Limit retries for confirmation prompts

## Context
In `src/click/termui.py`, the `prompt` function allows prompting for input with an optional confirmation prompt (`confirmation_prompt=True` or a custom string prompt). Currently, if the entered confirmation does not match the initial input, `prompt` displays an error and loops indefinitely until matching input is provided or the user aborts via SIGINT/EOF.

## Required behaviour
1. Add a `confirmation_retries` parameter to `prompt` in `src/click/termui.py` with default value `None` and type `int | None`.
2. When confirmation prompting is active (`confirmation_prompt` is `True` or a non-empty string), if the user's confirmation input does not match the initial input:
   - Echo the error message `Error: The two entered values do not match.` (honoring the `err` parameter as usual).
   - If `confirmation_retries` is not `None`, decrement the retries counter.
   - If the counter reaches `0` (or is `<= 0`), raise `click.Abort()`.
3. If `confirmation_retries` is `None` (the default), `prompt` must continue to loop indefinitely on mismatch as before.
4. If matching confirmation input is provided before retries are exhausted, `prompt` returns the processed value as expected.
5. If `confirmation_prompt` is false/falsy, `confirmation_retries` has no effect.
6. Update all `@t.overload` signatures for `prompt` in `src/click/termui.py` as well as the concrete definition to accept `confirmation_retries: int | None = None`.

## Interfaces
- `click.prompt` / `click.termui.prompt`:
  ```python
  def prompt(
      text: str,
      default: V | str | None = None,
      hide_input: bool = False,
      confirmation_prompt: bool | str = False,
      type: ParamType[V, str] | type[V] | None = None,
      value_proc: t.Callable[[str], V] | None = None,
      prompt_suffix: str = ": ",
      show_default: bool | str = True,
      err: bool = False,
      show_choices: bool = True,
      confirmation_retries: int | None = None,
  ) -> V:
  ```
- Exceptions:
  - `click.exceptions.Abort` (or `click.Abort`): raised when `confirmation_retries` reaches 0 upon mismatch.

## Examples
- **Successful match before retries exhausted**:
  `prompt("Password", hide_input=True, confirmation_prompt=True, confirmation_retries=2)`
  Input 1: `"secret"`
  Confirm 1: `"wrong"` -> Echoes `"Error: The two entered values do not match."`; remaining retries = 1.
  Input 2: `"secret"`
  Confirm 2: `"secret"` -> Returns `"secret"`.

- **Retries exhausted**:
  `prompt("Password", hide_input=True, confirmation_prompt=True, confirmation_retries=1)`
  Input 1: `"secret"`
  Confirm 1: `"wrong"` -> Echoes `"Error: The two entered values do not match."`; remaining retries = 0 -> Raises `click.Abort()`.

- **Default behaviour (`confirmation_retries=None`)**:
  `prompt("Password", hide_input=True, confirmation_prompt=True)`
  Allows unlimited retry attempts on mismatch without raising `click.Abort()`.

## Out of scope
- Modifying `click.confirm()`.
- Adding retry limits for type-validation failures (`UsageError`).

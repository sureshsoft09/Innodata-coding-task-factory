# Enforce Maximum Limit on Multiple Options

## Context
In `src/click/core.py`, the `Option` class represents command-line options. Currently, when an option specifies `multiple=True`, users can pass the option an unlimited number of times. We need to introduce an optional parameter, `max_multiple`, to restrict the maximum number of times a multiple option can be supplied.

## Required behaviour
1. Add `max_multiple: int | None = None` to `Option.__init__` with a default value of `None`, and store it as `self.max_multiple` on the `Option` instance.
2. In `Option.__init__`, if `max_multiple is not None` but `multiple` is `False`, raise `TypeError("max_multiple requires multiple=True")`.
3. In `Option.consume_value`, after extracting the value (and resolving any flag/prompt sentinels), check if `self.max_multiple is not None` and `value` is not missing (i.e. not `UNSET` or `None`). If `len(value) > self.max_multiple`, raise a `BadOptionUsage` exception.
4. The error message for the `BadOptionUsage` exception must be exactly:
   `"Option '{name}' can be provided at most {max_multiple} times."`
   where `{name}` is `self.name` and `{max_multiple}` is `self.max_multiple`.

## Interfaces
- `click.core.Option.__init__(..., max_multiple: int | None = None, **attrs)`
- `Option.max_multiple: int | None`
- `Option.consume_value(ctx: Context, opts: cabc.Mapping[str, Parameter]) -> tuple[t.Any, ParameterSource]`
- `click.exceptions.BadOptionUsage(option_name: str, message: str, ctx: Context | None = None)`

## Examples
- **Configuration error without `multiple=True`**:
  ```python
  Option(["--tag"], max_multiple=2)
  # Raises: TypeError("max_multiple requires multiple=True")
  ```

- **Valid configuration with `multiple=True`**:
  ```python
  opt = Option(["--tag"], multiple=True, max_multiple=2)
  assert opt.max_multiple == 2
  ```

- **CLI invocation within limit**:
  ```python
  @click.command()
  @click.option("--tag", multiple=True, max_multiple=2)
  def cli(tag):
      click.echo(", ".join(tag))

  # cli(["--tag", "a", "--tag", "b"]) -> exits 0 with "a, b"
  ```

- **CLI invocation exceeding limit**:
  ```python
  # cli(["--tag", "a", "--tag", "b", "--tag", "c"])
  # Raises BadOptionUsage with message: "Option 'tag' can be provided at most 2 times."
  ```

## Out of scope
- Adding `max_multiple` to `Argument`.
- Enforcing limits on options where `multiple=False`.
- Modifying help text generation or help formatting.
- Directly changing `click.decorators.option` (decorator keyword arguments are forwarded via `**attrs` to `Option`).

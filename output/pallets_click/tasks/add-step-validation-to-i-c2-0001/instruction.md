# Add step validation to IntRange

## Context
In `src/click/types.py`, the `IntRange` class extends `_NumberRangeBase` and `IntParamType` to validate integers within optional minimum and maximum bounds. Currently, it does not support restricting values to stepped intervals.

## Required behaviour
1. `IntRange.__init__` must accept an optional `step` keyword argument of type `int | None` with default value `None`.
2. Store `step` as an instance attribute `step` on `IntRange`.
3. If `step` is not `None` and `min` is `None`, `IntRange.__init__` must raise `TypeError("step requires a minimum value")`.
4. During `convert(value, param, ctx)`, after converting `value` to an integer and applying range/clamp checks (let's call this `clamped_value`), if `self.step` is not `None`, validate that `(clamped_value - self.min) % self.step == 0`.
5. If the step check fails (i.e., `(clamped_value - self.min) % self.step != 0`), `convert` must invoke:
   `self.fail(f"{value} is not a valid step. Must be a multiple of {self.step} from {self.min}.", param, ctx)`.
6. If the step check succeeds or `self.step` is `None`, `convert` must return the `clamped_value`.

## Interfaces
- Class `click.types.IntRange` (and imported as `click.IntRange`):
  ```python
  class IntRange(_NumberRangeBase[int, int], IntParamType):
      step: int | None

      def __init__(
          self,
          min: int | None = None,
          max: int | None = None,
          min_open: bool = False,
          max_open: bool = False,
          clamp: bool = False,
          step: int | None = None,
      ) -> None: ...

      def convert(
          self,
          value: t.Any,
          param: Parameter | None,
          ctx: Context | None,
      ) -> int: ...
  ```
- Error raised when `step` is provided without `min`: `TypeError` with message `"step requires a minimum value"`.
- Error raised on validation failure in `convert`: calls `self.fail(...)`, which raises `click.exceptions.BadParameter`.

## Examples
- `IntRange(step=2)` -> raises `TypeError("step requires a minimum value")`
- `IntRange(min=0, step=2).convert("4", None, None)` -> returns `4`
- `IntRange(min=1, max=10, step=2).convert(3, None, None)` -> returns `3`
- `IntRange(min=1, max=10, step=2).convert(4, None, None)` -> calls `fail("4 is not a valid step. Must be a multiple of 2 from 1.", None, None)` raising `BadParameter`.
- `IntRange(min=10, step=5).convert(12, None, None)` -> calls `fail("12 is not a valid step. Must be a multiple of 5 from 10.", None, None)` raising `BadParameter`.

## Out of scope
- Modifying `FloatRange` or adding step validation to floating-point ranges.
- Changing help text generation or `to_info_dict` serialization for `IntRange`.

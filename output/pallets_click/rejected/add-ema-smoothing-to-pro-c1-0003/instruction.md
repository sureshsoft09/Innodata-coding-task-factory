# Add EMA smoothing to ProgressBar ETA calculation

## Context
- `src/click/_termui_impl.py`: `ProgressBar` class implementation.
- `src/click/termui.py`: `progressbar` factory function and its type overloads.

## Required behaviour
1. `ProgressBar.__init__` and `click.progressbar` must accept an optional `eta_smoothing` parameter (type `float`), defaulting to `0.0`, and store it on `self.eta_smoothing`.
2. `eta_smoothing` must be within the range `0.0 <= eta_smoothing <= 1.0` (inclusive). If `eta_smoothing < 0.0` or `eta_smoothing > 1.0`, initialization must raise `ValueError("eta_smoothing must be between 0.0 and 1.0")`.
3. `ProgressBar` instances must initialize `self.last_step_time = 0.0` and `self.avg_time_per_iteration = 0.0`.
4. When `ProgressBar.make_step` recalculates ETA (when elapsed time since the previous ETA calculation is at least 1.0 second):
   - Calculate the elapsed time taken for the current step as `current_step_time` (measured as `time.time() - self.last_eta` prior to updating `last_eta`).
   - Assign `self.last_step_time = current_step_time`.
   - Update `self.avg_time_per_iteration` using the exponential moving average formula:
     `self.avg_time_per_iteration = self.eta_smoothing * current_step_time + (1 - self.eta_smoothing) * self.avg_time_per_iteration`.
5. The `ProgressBar.time_per_iteration` property must return `self.avg_time_per_iteration` if `self.eta_smoothing > 0`.
6. If `self.eta_smoothing == 0.0`, `ProgressBar.time_per_iteration` must retain its default behavior (the average of `self.avg`, or `0.0` if `self.avg` is empty).

## Interfaces
- `click._termui_impl.ProgressBar`:
  - `__init__(iterable, length=None, fill_char="#", empty_char=" ", bar_template="%(bar)s", info_sep="  ", hidden=False, show_eta=True, show_percent=None, show_pos=False, item_show_func=None, label=None, file=None, color=None, update_min_steps=1, width=30, eta_smoothing=0.0)`
  - Attribute `eta_smoothing: float`
  - Attribute `last_step_time: float`
  - Attribute `avg_time_per_iteration: float`
  - Property `time_per_iteration -> float`
- `click.termui.progressbar` (and its overloads):
  - Add `eta_smoothing: float = 0.0` to all function overloads and implementation, forwarding it to `ProgressBar`.
- Exceptions:
  - `ValueError("eta_smoothing must be between 0.0 and 1.0")` when `eta_smoothing < 0.0` or `eta_smoothing > 1.0`.

## Examples
- **Invalid smoothing parameter:**
  ```python
  progressbar(length=100, eta_smoothing=-0.1)
  # Raises: ValueError("eta_smoothing must be between 0.0 and 1.0")

  progressbar(length=100, eta_smoothing=1.5)
  # Raises: ValueError("eta_smoothing must be between 0.0 and 1.0")
  ```

- **EMA smoothing calculation:**
  ```python
  bar = ProgressBar(length=10, eta_smoothing=0.5)
  # Initial:
  # bar.last_step_time == 0.0
  # bar.avg_time_per_iteration == 0.0
  # bar.time_per_iteration == 0.0

  # Suppose 2.0 seconds elapse before the first ETA update:
  # current_step_time = 2.0
  # bar.last_step_time == 2.0
  # bar.avg_time_per_iteration == 0.5 * 2.0 + (1 - 0.5) * 0.0 == 1.0
  # bar.time_per_iteration == 1.0

  # Suppose 4.0 seconds elapse before the next ETA update:
  # current_step_time = 4.0
  # bar.last_step_time == 4.0
  # bar.avg_time_per_iteration == 0.5 * 4.0 + (1 - 0.5) * 1.0 == 2.5
  # bar.time_per_iteration == 2.5
  ```

- **Default smoothing (`eta_smoothing=0.0`):**
  ```python
  bar = ProgressBar(length=10, eta_smoothing=0.0)
  # bar.time_per_iteration calculates sum(bar.avg) / len(bar.avg) as before.
  ```

## Out of scope
- Modifying progress percentage calculation (`pct`), bar formatting (`format_bar`), or position formatting (`format_pos`).
- Changing the minimum 1.0-second interval check between ETA updates in `make_step`.
- Any other terminal UI utilities (`prompt`, `confirm`, `style`, `secho`).

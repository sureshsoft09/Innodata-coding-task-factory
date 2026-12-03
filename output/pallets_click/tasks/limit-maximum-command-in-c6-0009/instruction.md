# Limit Maximum Command Invocations Per Context

## Context
In `src/click/core.py`, the `Context` class manages CLI execution state and provides the `invoke` method for executing command callbacks.

## Required behaviour
1. Add a `max_invocations` keyword parameter to `Context.__init__` with default value `None`. Store it on `self.max_invocations`.
2. In `Context.__init__`, initialize `self.invocation_count = 0`.
3. In `Context.invoke`, increment `self.invocation_count` by 1 whenever `invoke` is called.
4. In `Context.invoke`, if `self.max_invocations` is not `None` and `self.invocation_count > self.max_invocations`, raise `RuntimeError("Maximum command invocations exceeded")` before executing the callback or creating a sub-context.
5. If `self.max_invocations` is `None`, no limit is enforced regardless of how many times `invoke` is called.

## Interfaces
- `Context.__init__(self, command: Command, parent: Context | None = None, ..., max_invocations: int | None = None)`
  - New attributes on `Context`: `max_invocations: int | None`, `invocation_count: int`
- `Context.invoke(self, callback: Command | t.Callable[..., V], /, *args: t.Any, **kwargs: t.Any) -> t.Any | V`
  - Raises `RuntimeError("Maximum command invocations exceeded")` when invocation count exceeds `max_invocations`.

## Examples
```python
@click.command()
@click.pass_context
def cmd(ctx):
    return ctx.parent.invocation_count

ctx = click.Context(cmd, max_invocations=2)
ctx.invoke(cmd)  # returns 1 (invocation_count == 1)
ctx.invoke(cmd)  # returns 2 (invocation_count == 2)
ctx.invoke(cmd)  # raises RuntimeError("Maximum command invocations exceeded")
```

## Out of scope
- Modifying `Command.invoke` directly (only `Context.invoke` should track invocations and raise the error).
- Resetting `invocation_count` across command calls or subcontexts.
- Propagating `max_invocations` limits automatically from parent contexts to child contexts unless explicitly passed.

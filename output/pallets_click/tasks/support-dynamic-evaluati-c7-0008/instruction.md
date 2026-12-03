# Support Dynamic Evaluation of Command Visibility

## Context
Command visibility in Click is currently controlled by a static boolean `hidden` attribute on `Command`. In `src/click/core.py`, `Group.format_commands` and `Command.to_info_dict` inspect `cmd.hidden` directly as a boolean. To support role-based access control (RBAC) and dynamic visibility based on execution context (e.g., user permissions or flags in `ctx.obj`), `hidden` must also support a callable that receives the current `Context`.

## Required behaviour
1. `Command.hidden` may be configured as either a boolean (`bool`) or a callable that accepts a single `Context` argument and returns a boolean (`Callable[[Context], bool]`).
2. In `Group.format_commands(ctx, formatter)`:
   - Check each subcommand's visibility. If `cmd.hidden` is callable, call `cmd.hidden(ctx)` to resolve whether it is hidden.
   - If `cmd.hidden` is not callable, treat `cmd.hidden` as a boolean flag as before.
   - Skip commands whose resolved hidden status is `True` when constructing the help output.
3. In `Command.to_info_dict(ctx)`:
   - If `self.hidden` is callable, evaluate `self.hidden(ctx)`.
   - Ensure the value associated with the `"hidden"` key in the returned dictionary is always a resolved `bool` (`True` or `False`).
4. Type hints for `Command.hidden` and the `hidden` parameter in `Command.__init__` must reflect `bool | cabc.Callable[[Context], bool]`.

## Interfaces
In `src/click/core.py`:

- `Command.__init__`:
  ```python
  def __init__(
      self,
      name: str | None,
      context_settings: cabc.MutableMapping[str, t.Any] | None = None,
      callback: t.Callable[..., t.Any] | None = None,
      params: list[Parameter] | None = None,
      help: str | None = None,
      epilog: str | None = None,
      options_metavar: str | None = "[OPTIONS]",
      add_help_option: bool = True,
      no_args_is_help: bool = False,
      hidden: bool | cabc.Callable[[Context], bool] = False,
      deprecated: bool | str = False,
  ) -> None:
  ```
- `Command.hidden: bool | cabc.Callable[[Context], bool]`
- `Command.to_info_dict(self, ctx: Context) -> dict[str, t.Any]`
- `Group.format_commands(self, ctx: Context, formatter: HelpFormatter) -> None`

## Examples

### 1. Help output with callable `hidden`
```python
import click

@click.group()
@click.pass_context
def cli(ctx):
    ctx.obj = {"is_admin": False}

def is_admin_hidden(ctx: click.Context) -> bool:
    return not (ctx.obj and ctx.obj.get("is_admin", False))

@cli.command(hidden=is_admin_hidden)
def admin_panel():
    """Admin only command."""
    pass

# When ctx.obj["is_admin"] is False, admin_panel does not appear in:
# cli.get_help(ctx)
```

### 2. Resolving `to_info_dict`
```python
cmd = click.Command("secret", hidden=lambda ctx: True)
ctx = click.Context(cmd)
info = cmd.to_info_dict(ctx)
assert info["hidden"] is True  # boolean True, not callable

cmd_visible = click.Command("public", hidden=lambda ctx: False)
ctx_vis = click.Context(cmd_visible)
info_vis = cmd_visible.to_info_dict(ctx_vis)
assert info_vis["hidden"] is False
```

## Out of scope
- Dynamic visibility for parameters (`Option.hidden` or `Argument`).
- Shell completion command filtering (`_complete_visible_commands`).
- Caching callable return values across invocations.

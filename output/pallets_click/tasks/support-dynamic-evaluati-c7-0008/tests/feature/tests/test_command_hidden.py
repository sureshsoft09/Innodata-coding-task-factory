import click
from click.testing import CliRunner


def test_dynamic_hidden_in_help():
    @click.group()
    @click.pass_context
    def cli(ctx):
        pass

    def is_hidden(ctx):
        return ctx.obj == "hide"

    @cli.command(hidden=is_hidden)
    def cmd1():
        """Command 1"""
        pass

    @cli.command(hidden=False)
    def cmd2():
        """Command 2"""
        pass

    runner = CliRunner()
    
    # Test when hidden evaluates to True
    result = runner.invoke(cli, ["--help"], obj="hide")
    assert result.exit_code == 0
    assert "cmd1" not in result.output
    assert "cmd2" in result.output

    # Test when hidden evaluates to False
    result = runner.invoke(cli, ["--help"], obj="show")
    assert result.exit_code == 0
    assert "cmd1" in result.output
    assert "cmd2" in result.output


def test_dynamic_hidden_to_info_dict():
    def is_hidden(ctx):
        return ctx.obj == "hide"

    cmd = click.Command("cmd", hidden=is_hidden)
    
    ctx_hide = click.Context(cmd, obj="hide")
    info_hide = cmd.to_info_dict(ctx_hide)
    assert info_hide["hidden"] is True

    ctx_show = click.Context(cmd, obj="show")
    info_show = cmd.to_info_dict(ctx_show)
    assert info_show["hidden"] is False


def test_static_hidden_to_info_dict():
    cmd_hidden = click.Command("cmd1", hidden=True)
    ctx1 = click.Context(cmd_hidden)
    assert cmd_hidden.to_info_dict(ctx1)["hidden"] is True

    cmd_visible = click.Command("cmd2", hidden=False)
    ctx2 = click.Context(cmd_visible)
    assert cmd_visible.to_info_dict(ctx2)["hidden"] is False


def test_group_format_commands_dynamic_hidden():
    def is_hidden(ctx):
        return ctx.obj == "hide"

    cmd1 = click.Command("cmd1", hidden=is_hidden, short_help="Command 1")
    cmd2 = click.Command("cmd2", hidden=False, short_help="Command 2")
    
    grp = click.Group("cli", commands={"cmd1": cmd1, "cmd2": cmd2})
    
    ctx_hide = click.Context(grp, obj="hide")
    formatter_hide = ctx_hide.make_formatter()
    grp.format_commands(ctx_hide, formatter_hide)
    output_hide = formatter_hide.getvalue()
    assert "cmd1" not in output_hide
    assert "cmd2" in output_hide

    ctx_show = click.Context(grp, obj="show")
    formatter_show = ctx_show.make_formatter()
    grp.format_commands(ctx_show, formatter_show)
    output_show = formatter_show.getvalue()
    assert "cmd1" in output_show
    assert "cmd2" in output_show


def test_command_default_hidden():
    cmd = click.Command("cmd")
    assert cmd.hidden is False


def test_command_hidden_type_hint():
    from click.core import Command
    assert "Callable" in str(Command.__annotations__.get("hidden", ""))
    assert "Callable" in str(Command.__init__.__annotations__.get("hidden", ""))

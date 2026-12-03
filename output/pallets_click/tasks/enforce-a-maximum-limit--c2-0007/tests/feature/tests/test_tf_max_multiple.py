import pytest
import click
from click.testing import CliRunner


def test_max_multiple_init_signature():
    import inspect
    sig = inspect.signature(click.Option.__init__)
    assert "max_multiple" in sig.parameters
    assert sig.parameters["max_multiple"].default is None


def test_max_multiple_requires_multiple():
    with pytest.raises(TypeError, match="max_multiple requires multiple=True"):
        click.Option(["--tag"], max_multiple=2)


def test_max_multiple_valid_config():
    opt = click.Option(["--tag"], multiple=True, max_multiple=2)
    assert opt.max_multiple == 2


def test_max_multiple_none_multiple_false():
    opt = click.Option(["--tag"], multiple=False, max_multiple=None)
    assert opt.max_multiple is None


def test_max_multiple_within_limit(runner):
    @click.command()
    @click.option("--tag", multiple=True, max_multiple=2)
    def cli(tag):
        click.echo(",".join(tag))

    result = runner.invoke(cli, ["--tag", "a", "--tag", "b"])
    assert result.exit_code == 0
    assert result.output == "a,b\n"


def test_max_multiple_exceeds_limit(runner):
    @click.command()
    @click.option("--tag", multiple=True, max_multiple=2)
    def cli(tag):
        click.echo(",".join(tag))

    result = runner.invoke(cli, ["--tag", "a", "--tag", "b", "--tag", "c"])
    assert result.exit_code != 0
    assert "Option 'tag' can be provided at most 2 times." in result.output


def test_max_multiple_no_values(runner):
    @click.command()
    @click.option("--tag", multiple=True, max_multiple=2)
    def cli(tag):
        click.echo("empty" if not tag else ",".join(tag))

    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "empty\n"


def test_max_multiple_envvar_exceeds_limit(runner):
    @click.command()
    @click.option("--tag", multiple=True, max_multiple=2, envvar="TAGS")
    def cli(tag):
        click.echo(",".join(tag))

    result = runner.invoke(cli, [], env={"TAGS": "a b c"})
    assert result.exit_code != 0
    assert "Option 'tag' can be provided at most 2 times." in result.output


def test_max_multiple_default_exceeds_limit(runner):
    @click.command()
    @click.option("--tag", multiple=True, max_multiple=2, default=["a", "b", "c"])
    def cli(tag):
        click.echo(",".join(tag))

    result = runner.invoke(cli, [])
    assert result.exit_code != 0
    assert "Option 'tag' can be provided at most 2 times." in result.output


def test_max_multiple_zero(runner):
    @click.command()
    @click.option("--tag", multiple=True, max_multiple=0)
    def cli(tag):
        click.echo(",".join(tag))

    result = runner.invoke(cli, ["--tag", "a"])
    assert result.exit_code != 0
    assert "Option 'tag' can be provided at most 0 times." in result.output

    result = runner.invoke(cli, [])
    assert result.exit_code == 0


def test_max_multiple_flag(runner):
    @click.command()
    @click.option("-v", "--verbose", multiple=True, is_flag=True, max_multiple=2)
    def cli(verbose):
        click.echo(str(len(verbose)))

    result = runner.invoke(cli, ["-v", "-v"])
    assert result.exit_code == 0
    assert result.output == "2\n"

    result = runner.invoke(cli, ["-v", "-v", "-v"])
    assert result.exit_code != 0
    assert "Option 'verbose' can be provided at most 2 times." in result.output


def test_max_multiple_none(runner):
    @click.command()
    @click.option("--tag", multiple=True, max_multiple=None)
    def cli(tag):
        click.echo(",".join(tag))

    result = runner.invoke(cli, ["--tag", "a", "--tag", "b", "--tag", "c"])
    assert result.exit_code == 0
    assert result.output == "a,b,c\n"


def test_max_multiple_nargs(runner):
    @click.command()
    @click.option("--tag", multiple=True, nargs=2, max_multiple=2)
    def cli(tag):
        click.echo(str(len(tag)))

    result = runner.invoke(cli, ["--tag", "a", "b", "--tag", "c", "d"])
    assert result.exit_code == 0
    assert result.output == "2\n"

    result = runner.invoke(cli, ["--tag", "a", "b", "--tag", "c", "d", "--tag", "e", "f"])
    assert result.exit_code != 0
    assert "Option 'tag' can be provided at most 2 times." in result.output

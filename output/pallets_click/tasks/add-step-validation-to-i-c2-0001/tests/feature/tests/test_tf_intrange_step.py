import pytest
import click
from click.exceptions import BadParameter


def test_intrange_step_requires_min():
    with pytest.raises(TypeError, match="step requires a minimum value"):
        click.IntRange(step=2)
        
    with pytest.raises(TypeError, match="step requires a minimum value"):
        click.IntRange(max=10, step=2)


def test_intrange_step_attribute():
    type_ = click.IntRange(min=0, step=2)
    assert type_.step == 2

    type_none = click.IntRange(min=0)
    assert type_none.step is None


def test_intrange_step_valid():
    type_ = click.IntRange(min=0, step=2)
    assert type_.convert("4", None, None) == 4
    assert type_.convert(6, None, None) == 6


def test_intrange_step_valid_with_max():
    type_ = click.IntRange(min=1, max=10, step=2)
    assert type_.convert(3, None, None) == 3
    assert type_.convert("9", None, None) == 9


def test_intrange_step_invalid():
    type_ = click.IntRange(min=1, max=10, step=2)
    with pytest.raises(BadParameter) as exc_info:
        type_.convert(4, None, None)
    assert "4 is not a valid step. Must be a multiple of 2 from 1." in str(exc_info.value)


def test_intrange_step_invalid_no_max():
    type_ = click.IntRange(min=10, step=5)
    with pytest.raises(BadParameter) as exc_info:
        type_.convert(12, None, None)
    assert "12 is not a valid step. Must be a multiple of 5 from 10." in str(exc_info.value)


def test_intrange_step_none():
    type_ = click.IntRange(min=0)
    assert type_.convert(3, None, None) == 3


def test_intrange_step_negative_value():
    type_ = click.IntRange(min=-10, step=3)
    assert type_.convert(-4, None, None) == -4


def test_intrange_step_negative_value_invalid():
    type_ = click.IntRange(min=-10, step=3)
    with pytest.raises(BadParameter) as exc_info:
        type_.convert(-5, None, None)
    assert "-5 is not a valid step. Must be a multiple of 3 from -10." in str(exc_info.value)


def test_intrange_step_clamp_valid():
    type_ = click.IntRange(min=0, max=9, step=3, clamp=True)
    assert type_.convert(12, None, None) == 9
    assert type_.convert(-5, None, None) == 0


def test_intrange_step_clamp_invalid():
    type_ = click.IntRange(min=0, max=10, step=3, clamp=True)
    with pytest.raises(BadParameter) as exc_info:
        type_.convert(12, None, None)
    assert "12 is not a valid step. Must be a multiple of 3 from 0." in str(exc_info.value)


def test_intrange_step_cli(runner):
    @click.command()
    @click.option("--val", type=click.IntRange(min=2, max=20, step=3))
    def cli(val):
        click.echo(val)

    result = runner.invoke(cli, ["--val", "5"])
    assert result.exit_code == 0
    assert result.output == "5\n"

    result = runner.invoke(cli, ["--val", "6"])
    assert result.exit_code != 0
    assert "6 is not a valid step. Must be a multiple of 3 from 2." in result.output

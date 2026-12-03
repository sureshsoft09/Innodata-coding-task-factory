import click
import pytest
from click.testing import CliRunner


def test_prompt_confirmation_retries_success():
    runner = CliRunner()
    
    @click.command()
    def cli():
        val = click.prompt("Password", confirmation_prompt=True, confirmation_retries=2)
        click.echo(f"Result: {val}")
        
    result = runner.invoke(cli, input="secret\nwrong\nsecret\nsecret\n")
    assert not result.exception
    assert "Error: The two entered values do not match." in result.output
    assert "Result: secret" in result.output


def test_prompt_confirmation_retries_exhausted():
    runner = CliRunner()
    
    @click.command()
    def cli():
        click.prompt("Password", confirmation_prompt=True, confirmation_retries=1)
        
    result = runner.invoke(cli, input="secret\nwrong\nsecret\nsecret\n", standalone_mode=False)
    assert isinstance(result.exception, click.Abort)
    assert "Error: The two entered values do not match." in result.output


def test_prompt_confirmation_retries_none():
    runner = CliRunner()
    
    @click.command()
    def cli():
        val = click.prompt("Password", confirmation_prompt=True, confirmation_retries=None)
        click.echo(f"Result: {val}")
        
    result = runner.invoke(cli, input="secret\nwrong1\nsecret\nwrong2\nsecret\nwrong3\nsecret\nsecret\n")
    assert not result.exception
    assert result.output.count("Error: The two entered values do not match.") == 3
    assert "Result: secret" in result.output


def test_prompt_confirmation_retries_default():
    runner = CliRunner()
    
    @click.command()
    def cli():
        val = click.prompt("Password", confirmation_prompt=True)
        click.echo(f"Result: {val}")
        
    result = runner.invoke(cli, input="secret\nwrong1\nsecret\nsecret\n")
    assert not result.exception
    assert result.output.count("Error: The two entered values do not match.") == 1
    assert "Result: secret" in result.output


def test_prompt_confirmation_retries_no_confirmation():
    runner = CliRunner()
    
    @click.command()
    def cli():
        val = click.prompt("Password", confirmation_prompt=False, confirmation_retries=1)
        click.echo(f"Result: {val}")
        
    result = runner.invoke(cli, input="secret\n")
    assert not result.exception
    assert "Result: secret" in result.output


def test_prompt_confirmation_retries_zero():
    runner = CliRunner()
    
    @click.command()
    def cli():
        click.prompt("Password", confirmation_prompt=True, confirmation_retries=0)
        
    result = runner.invoke(cli, input="secret\nwrong\nsecret\nsecret\n", standalone_mode=False)
    assert isinstance(result.exception, click.Abort)
    assert "Error: The two entered values do not match." in result.output


def test_prompt_confirmation_retries_negative():
    runner = CliRunner()
    
    @click.command()
    def cli():
        click.prompt("Password", confirmation_prompt=True, confirmation_retries=-1)
        
    result = runner.invoke(cli, input="secret\nwrong\nsecret\nsecret\n", standalone_mode=False)
    assert isinstance(result.exception, click.Abort)
    assert "Error: The two entered values do not match." in result.output


def test_prompt_confirmation_retries_custom_prompt():
    runner = CliRunner()
    
    @click.command()
    def cli():
        click.prompt("Password", confirmation_prompt="Confirm Password", confirmation_retries=1)
        
    result = runner.invoke(cli, input="secret\nwrong\nsecret\nsecret\n", standalone_mode=False)
    assert isinstance(result.exception, click.Abort)
    assert "Confirm Password" in result.output


def test_prompt_confirmation_retries_correct_first_try():
    runner = CliRunner()
    
    @click.command()
    def cli():
        val = click.prompt("Password", confirmation_prompt=True, confirmation_retries=1)
        click.echo(f"Result: {val}")
        
    result = runner.invoke(cli, input="secret\nsecret\n")
    assert not result.exception
    assert "Error: The two entered values do not match." not in result.output
    assert "Result: secret" in result.output


def test_prompt_overloads_have_confirmation_retries():
    import ast
    import pathlib
    import click.termui
    
    source = pathlib.Path(click.termui.__file__).read_text()
    module = ast.parse(source)
    
    prompt_defs = [
        node for node in module.body 
        if isinstance(node, ast.FunctionDef) and node.name == 'prompt'
    ]
    
    assert len(prompt_defs) >= 3, "Expected at least 2 overloads and 1 concrete definition"
    
    for node in prompt_defs:
        args = node.args.args + node.args.kwonlyargs
        arg_names = [arg.arg for arg in args]
        assert "confirmation_retries" in arg_names, f"confirmation_retries missing in a prompt definition at line {node.lineno}"

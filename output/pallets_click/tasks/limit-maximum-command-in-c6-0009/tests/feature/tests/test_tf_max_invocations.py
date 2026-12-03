import click
import pytest


def test_max_invocations_default_none():
    @click.command()
    def cmd():
        pass

    ctx = click.Context(cmd)
    assert ctx.max_invocations is None
    assert ctx.invocation_count == 0
    
    for _ in range(5):
        ctx.invoke(cmd)
        
    assert ctx.invocation_count == 5


def test_max_invocations_enforced():
    @click.command()
    @click.pass_context
    def cmd(ctx):
        return ctx.parent.invocation_count

    ctx = click.Context(cmd, max_invocations=2)
    
    assert ctx.invoke(cmd) == 1
    assert ctx.invoke(cmd) == 2
    
    with pytest.raises(RuntimeError, match="Maximum command invocations exceeded"):
        ctx.invoke(cmd)
        
    assert ctx.invocation_count == 3


def test_max_invocations_zero():
    @click.command()
    def cmd():
        pass

    ctx = click.Context(cmd, max_invocations=0)
    
    with pytest.raises(RuntimeError, match="Maximum command invocations exceeded"):
        ctx.invoke(cmd)
        
    assert ctx.invocation_count == 1


def test_max_invocations_negative():
    @click.command()
    def cmd():
        pass

    ctx = click.Context(cmd, max_invocations=-1)
    
    with pytest.raises(RuntimeError, match="Maximum command invocations exceeded"):
        ctx.invoke(cmd)


def test_max_invocations_callable():
    @click.command()
    def cmd():
        pass

    ctx = click.Context(cmd, max_invocations=1)
    
    def my_callback():
        return "ok"
        
    assert ctx.invoke(my_callback) == "ok"
    
    with pytest.raises(RuntimeError, match="Maximum command invocations exceeded"):
        ctx.invoke(my_callback)


def test_max_invocations_exception_in_callback():
    @click.command()
    def cmd():
        raise ValueError("test")

    ctx = click.Context(cmd, max_invocations=2)
    
    with pytest.raises(ValueError, match="test"):
        ctx.invoke(cmd)
        
    assert ctx.invocation_count == 1
    
    with pytest.raises(ValueError, match="test"):
        ctx.invoke(cmd)
        
    assert ctx.invocation_count == 2
    
    with pytest.raises(RuntimeError, match="Maximum command invocations exceeded"):
        ctx.invoke(cmd)
        
    assert ctx.invocation_count == 3

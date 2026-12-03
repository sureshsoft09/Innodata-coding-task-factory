import inspect

import click
from click.shell_completion import memoize_completion


def test_memoize_completion_signature():
    @memoize_completion
    def complete_fn(ctx, param, incomplete):
        pass

    sig = inspect.signature(complete_fn, follow_wrapped=False)
    assert list(sig.parameters.keys()) == ["ctx", "param", "incomplete"]


def test_memoize_completion_basic():
    call_count = 0

    @memoize_completion
    def complete_fn(ctx, param, incomplete):
        nonlocal call_count
        call_count += 1
        return [f"{incomplete}1", f"{incomplete}2"]

    cmd = click.Command("test")
    ctx = click.Context(cmd)
    param = click.Option(["--foo"])

    # First call
    res1 = complete_fn(ctx=ctx, param=param, incomplete="a")
    assert call_count == 1
    assert res1 == ["a1", "a2"]
    assert ctx.meta["completion_cache"] == {("foo", "a"): ["a1", "a2"]}

    # Second call, same args
    res2 = complete_fn(ctx=ctx, param=param, incomplete="a")
    assert call_count == 1
    assert res2 == ["a1", "a2"]


def test_memoize_completion_different_incomplete():
    call_count = 0

    @memoize_completion
    def complete_fn(ctx, param, incomplete):
        nonlocal call_count
        call_count += 1
        return [incomplete]

    cmd = click.Command("test")
    ctx = click.Context(cmd)
    param = click.Option(["--foo"])

    complete_fn(ctx, param, "a")
    assert call_count == 1

    complete_fn(ctx, param, "b")
    assert call_count == 2


def test_memoize_completion_different_param():
    call_count = 0

    @memoize_completion
    def complete_fn(ctx, param, incomplete):
        nonlocal call_count
        call_count += 1
        return [incomplete]

    cmd = click.Command("test")
    ctx = click.Context(cmd)
    param1 = click.Option(["--foo"])
    param2 = click.Option(["--bar"])

    complete_fn(ctx, param1, "a")
    assert call_count == 1

    complete_fn(ctx, param2, "a")
    assert call_count == 2


def test_memoize_completion_different_ctx():
    call_count = 0

    @memoize_completion
    def complete_fn(ctx, param, incomplete):
        nonlocal call_count
        call_count += 1
        return [incomplete]

    cmd = click.Command("test")
    ctx1 = click.Context(cmd)
    ctx2 = click.Context(cmd)
    param = click.Option(["--foo"])

    complete_fn(ctx1, param, "a")
    assert call_count == 1

    complete_fn(ctx2, param, "a")
    assert call_count == 2


def test_memoize_completion_metadata():
    @memoize_completion
    def my_complete_fn(ctx, param, incomplete):
        """My docstring."""
        pass

    assert my_complete_fn.__name__ == "my_complete_fn"
    assert my_complete_fn.__doc__ == "My docstring."


def test_memoize_completion_existing_cache():
    call_count = 0

    @memoize_completion
    def complete_fn(ctx, param, incomplete):
        nonlocal call_count
        call_count += 1
        return [incomplete]

    cmd = click.Command("test")
    ctx = click.Context(cmd)
    ctx.meta["completion_cache"] = {("foo", "a"): ["cached_a"]}
    param = click.Option(["--foo"])

    res = complete_fn(ctx, param, "a")
    assert call_count == 0
    assert res == ["cached_a"]

    # Cache miss
    res2 = complete_fn(ctx, param, "b")
    assert call_count == 1
    assert res2 == ["b"]
    assert ctx.meta["completion_cache"][("foo", "b")] == ["b"]


def test_memoize_completion_none_return():
    call_count = 0

    @memoize_completion
    def complete_fn(ctx, param, incomplete):
        nonlocal call_count
        call_count += 1
        return None

    cmd = click.Command("test")
    ctx = click.Context(cmd)
    param = click.Option(["--foo"])

    res1 = complete_fn(ctx, param, "a")
    assert call_count == 1
    assert res1 is None

    res2 = complete_fn(ctx, param, "a")
    assert call_count == 1
    assert res2 is None

# Add memoization decorator for shell completion

## Context
Click supports custom shell completion functions passed to parameter definitions via the `shell_complete` argument. Some shell completion functions perform expensive operations (e.g., file system scans, subprocess calls, network requests). A decorator is needed in `src/click/shell_completion.py` to memoize completion results scoped to the current Click context (`Context.meta`).

## Required behaviour
1. Define a decorator named `memoize_completion` in `src/click/shell_completion.py`.
2. `memoize_completion` wraps a completion function that has the signature `(ctx, param, incomplete)`.
3. The wrapper function must preserve the wrapped function's metadata (e.g., `__name__`, `__doc__`) using `functools.wraps`.
4. When invoked, the wrapped function must retrieve or initialize a cache dictionary stored on `ctx.meta` using `ctx.meta.setdefault("completion_cache", {})`.
5. The cache key must be a 2-tuple of `(param.name, incomplete)`.
6. If the cache key is already present in `completion_cache`, the wrapper must return the cached result without calling the underlying completion function.
7. If the cache key is not present, the wrapper must invoke the underlying completion function with `(ctx, param, incomplete)`, store the returned result in `completion_cache` under the cache key, and return that result.
8. Different `incomplete` strings or different `param.name` values must be cached under separate keys. Different `ctx` instances maintain their own independent cache dictionaries via their respective `ctx.meta`.

## Interfaces
- `click.shell_completion.memoize_completion(f)`: Decorator accepting a completion callable `f(ctx, param, incomplete)` and returning a decorated completion callable `wrapper(ctx, param, incomplete)`.

## Examples
```python
from click.shell_completion import memoize_completion

call_count = 0

@memoize_completion
def complete_fn(ctx, param, incomplete):
    nonlocal call_count
    call_count += 1
    return [item for item in ["apple", "banana", "apricot"] if item.startswith(incomplete)]

# First call with incomplete="ap":
# - Calls complete_fn -> returns ["apple", "apricot"]
# - call_count becomes 1
# - ctx.meta["completion_cache"][("my_param", "ap")] == ["apple", "apricot"]
res1 = complete_fn(ctx, param, "ap")

# Second call with the same ctx, param, and incomplete="ap":
# - Does not call complete_fn (call_count remains 1)
# - Returns cached ["apple", "apricot"]
res2 = complete_fn(ctx, param, "ap")

# Call with incomplete="b":
# - Cache miss -> calls complete_fn -> call_count becomes 2
# - Returns ["banana"]
res3 = complete_fn(ctx, param, "b")
```

## Out of scope
- Modifying built-in completion logic or automatically applying `memoize_completion` to default completion generators.
- Global or persistent cross-context caching beyond `ctx.meta["completion_cache"]`.
- Cache invalidation or TTL-based expiration policies.

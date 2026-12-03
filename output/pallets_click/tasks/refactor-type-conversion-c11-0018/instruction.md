# Refactor Type Conversion to Use a Pluggable Registry

## Context
In `src/click/types.py`, `convert_type` currently hardcodes the mappings from Python standard types (`str`, `int`, `float`, `bool`) to their Click `ParamType` counterparts (`STRING`, `INT`, `FLOAT`, `BOOL`). This refactor extracts those mappings into a pluggable module-level dictionary and adds a public registration function so that users can register custom type conversions.

## Required behaviour
1. Define a module-level dictionary `TYPE_REGISTRY` in `click.types` that maps Python types to `ParamType` instances.
2. `TYPE_REGISTRY` must initially contain mappings for all existing default types:
   - `str` -> `STRING`
   - `int` -> `INT`
   - `float` -> `FLOAT`
   - `bool` -> `BOOL`
3. Provide a public function `register_type(python_type, param_type)` in `click.types` that adds or overwrites the mapping of `python_type` to `param_type` in `TYPE_REGISTRY`. The function returns `None`.
4. Refactor `convert_type(ty=None, default=None)` in `click.types` to use `TYPE_REGISTRY`:
   - Determine the candidate type (`guessed = _guess_type(ty, default)`).
   - If `guessed` is a `tuple`, return `Tuple(guessed)` as before.
   - Look up `guessed` in `TYPE_REGISTRY`. If present, return the mapped `ParamType` instance from `TYPE_REGISTRY`. Registry lookup must safely handle unhashable values by falling through.
   - If `guessed` is not found in `TYPE_REGISTRY`:
     - If `guessed` is an instance of `ParamType`, return `guessed`.
     - If `guessed` is `None` or was inferred from an unmapped default (`is_guessed`), return `STRING`.
     - If `guessed` is an uninstantiated subclass of `ParamType` in debug mode (`__debug__`), raise `AssertionError` with message `"Attempted to use an uninstantiated parameter type ({guessed})."`.
     - Otherwise, return `FuncParamType(guessed)`.
5. Overwriting an existing mapping via `register_type(int, custom_int_type)` or directly in `TYPE_REGISTRY` must cause subsequent `convert_type(int)` calls (and calls inferring `int` from default values) to return the updated `custom_int_type`.
6. Registering a new Python class `register_type(CustomClass, custom_param_type)` must cause `convert_type(CustomClass)` and `convert_type(default=CustomClass())` to return `custom_param_type` instead of falling back to `FuncParamType`.

## Interfaces

In `click.types` (`src/click/types.py`):

```python
TYPE_REGISTRY: dict[t.Any, ParamType[t.Any]]

def register_type(python_type: t.Any, param_type: ParamType[t.Any]) -> None:
    """Register a Python type to a ParamType in TYPE_REGISTRY."""

def convert_type(
    ty: t.Any | None = None, default: t.Any | None = None
) -> ParamType[t.Any]:
    """Find the most appropriate ParamType for the given Python type or default value."""
```

## Examples

### Default Lookup
```python
from click.types import convert_type, INT, STRING, FLOAT, BOOL

convert_type(int)      # -> INT
convert_type(str)      # -> STRING
convert_type(float)    # -> FLOAT
convert_type(bool)     # -> BOOL
convert_type(None, 42) # -> INT
convert_type()         # -> STRING
```

### Registering a Custom Type
```python
from click.types import ParamType, convert_type, register_type

class CustomClass:
    pass

class CustomParamType(ParamType):
    name = "custom"

custom_type_instance = CustomParamType()
register_type(CustomClass, custom_type_instance)

convert_type(CustomClass)               # -> custom_type_instance
convert_type(default=CustomClass())     # -> custom_type_instance
```

### Overwriting a Registered Type
```python
from click.types import ParamType, convert_type, register_type

class HexIntType(ParamType):
    name = "hex_int"

hex_int = HexIntType()
register_type(int, hex_int)
convert_type(int)  # -> hex_int
```

## Out of scope
- Modifying parameter parsing logic outside `convert_type`.
- Modifying `ParamType` subclasses or other conversion mechanisms (`Choice`, `Path`, `File`, etc.).
- Automatically detecting subclasses of registered types via `isinstance`/`issubclass` (lookups must match keys in `TYPE_REGISTRY`).

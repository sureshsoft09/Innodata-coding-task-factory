import pytest
import click
from click.types import (
    STRING,
    INT,
    FLOAT,
    BOOL,
    ParamType,
    FuncParamType,
    Tuple,
    convert_type,
)

def test_initial_registry():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    TYPE_REGISTRY = click.types.TYPE_REGISTRY
    assert TYPE_REGISTRY[str] is STRING
    assert TYPE_REGISTRY[int] is INT
    assert TYPE_REGISTRY[float] is FLOAT
    assert TYPE_REGISTRY[bool] is BOOL

def test_register_type():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    TYPE_REGISTRY = click.types.TYPE_REGISTRY
    register_type = click.types.register_type

    class CustomType:
        pass

    class CustomParamType(ParamType):
        name = "custom"

    custom_param = CustomParamType()
    
    assert CustomType not in TYPE_REGISTRY
    
    result = register_type(CustomType, custom_param)
    assert result is None
    
    assert TYPE_REGISTRY[CustomType] is custom_param
    assert convert_type(CustomType) is custom_param
    assert convert_type(default=CustomType()) is custom_param

    del TYPE_REGISTRY[CustomType]

def test_overwrite_default_type():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    TYPE_REGISTRY = click.types.TYPE_REGISTRY
    register_type = click.types.register_type

    class HexIntType(ParamType):
        name = "hex_int"

    hex_int = HexIntType()
    original_int = TYPE_REGISTRY[int]
    
    try:
        register_type(int, hex_int)
        assert TYPE_REGISTRY[int] is hex_int
        assert convert_type(int) is hex_int
        assert convert_type(default=42) is hex_int
    finally:
        TYPE_REGISTRY[int] = original_int

def test_convert_type_unhashable_ty():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    class UnhashableCallable:
        __hash__ = None
        __name__ = "unhashable"
        def __call__(self, x):
            return x
    unhashable = UnhashableCallable()
    param_type = convert_type(ty=unhashable)
    assert isinstance(param_type, FuncParamType)
    assert param_type.func is unhashable

def test_convert_type_unmapped_default():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    class Unmapped:
        pass

    param_type = convert_type(default=Unmapped())
    assert param_type is STRING

def test_convert_type_unmapped_ty():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    class Unmapped:
        pass

    param_type = convert_type(ty=Unmapped)
    assert isinstance(param_type, FuncParamType)
    assert param_type.func is Unmapped

def test_convert_type_uninstantiated_param_type():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    class MyParamType(ParamType):
        name = "my"

    with pytest.raises(AssertionError, match="Attempted to use an uninstantiated parameter type"):
        convert_type(MyParamType)

def test_convert_type_instance_fallback():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    class MyClass:
        __name__ = "MyClass"
        def __call__(self, x):
            return x
    
    instance = MyClass()
    param_type = convert_type(ty=instance)
    assert isinstance(param_type, FuncParamType)
    assert param_type.func is instance

def test_convert_type_none():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    assert convert_type(None) is STRING
    assert convert_type(None, None) is STRING
    assert convert_type() is STRING

def test_convert_type_tuple():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    param_type = convert_type((int, str))
    assert isinstance(param_type, Tuple)
    assert param_type.types[0] is INT
    assert param_type.types[1] is STRING

def test_convert_type_param_type_instance():
    import click.types
    assert hasattr(click.types, "TYPE_REGISTRY")
    instance = click.IntRange(0, 10)
    assert convert_type(instance) is instance

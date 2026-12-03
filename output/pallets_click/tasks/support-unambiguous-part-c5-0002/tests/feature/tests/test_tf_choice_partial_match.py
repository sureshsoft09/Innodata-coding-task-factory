import pytest
import click
from click.exceptions import BadParameter
import enum


def test_choice_partial_match_init():
    c1 = click.Choice(["a", "b"])
    assert c1.partial_match is False
    assert c1.case_sensitive is True

    c2 = click.Choice(["a", "b"], partial_match=True)
    assert c2.partial_match is True


def test_choice_partial_match_prefix_only():
    c = click.Choice(["caterpillar"], partial_match=True)
    with pytest.raises(BadParameter) as exc_info:
        c.convert("ter", None, None)
    assert "'ter' is not 'caterpillar'." in str(exc_info.value)
    
    with pytest.raises(BadParameter):
        c.convert("pillar", None, None)


def test_choice_exact_match_with_partial_enabled():
    c = click.Choice(["cat", "caterpillar"], partial_match=True)
    assert c.convert("cat", None, None) == "cat"


def test_choice_unique_prefix_match():
    c = click.Choice(["cat", "dog"], partial_match=True)
    assert c.convert("c", None, None) == "cat"
    assert c.convert("ca", None, None) == "cat"
    assert c.convert("do", None, None) == "dog"


def test_choice_case_insensitive_prefix_match():
    c = click.Choice(["Apple", "Banana"], case_sensitive=False, partial_match=True)
    assert c.convert("app", None, None) == "Apple"
    assert c.convert("b", None, None) == "Banana"


def test_choice_ambiguous_prefix_match():
    c = click.Choice(["cat", "caterpillar"], partial_match=True)
    with pytest.raises(BadParameter) as exc_info:
        c.convert("ca", None, None)
    assert "'ca' is ambiguous. Possible matches: cat, caterpillar" in str(exc_info.value)


def test_choice_no_prefix_match():
    c = click.Choice(["cat", "dog"], partial_match=True)
    with pytest.raises(BadParameter) as exc_info:
        c.convert("z", None, None)
    assert "'z' is not one of 'cat', 'dog'." in str(exc_info.value)


def test_choice_partial_match_disabled():
    c = click.Choice(["cat", "dog"])
    with pytest.raises(BadParameter) as exc_info:
        c.convert("ca", None, None)
    assert "'ca' is not one of 'cat', 'dog'." in str(exc_info.value)


def test_choice_ambiguous_prefix_preserves_order():
    c = click.Choice(["dog", "caterpillar", "cat"], partial_match=True)
    with pytest.raises(BadParameter) as exc_info:
        c.convert("ca", None, None)
    assert "'ca' is ambiguous. Possible matches: caterpillar, cat" in str(exc_info.value)


def test_choice_case_sensitive_prefix_match():
    c = click.Choice(["Apple", "Banana"], case_sensitive=True, partial_match=True)
    with pytest.raises(BadParameter):
        c.convert("app", None, None)
    assert c.convert("App", None, None) == "Apple"


class MyEnum(enum.Enum):
    CAT = 1
    CATERPILLAR = 2


def test_choice_non_string_choices():
    c = click.Choice([MyEnum.CAT, MyEnum.CATERPILLAR], case_sensitive=False, partial_match=True)
    assert c.convert("cat", None, None) == MyEnum.CAT
    assert c.convert("cater", None, None) == MyEnum.CATERPILLAR
    
    with pytest.raises(BadParameter) as exc_info:
        c.convert("ca", None, None)
    assert "'ca' is ambiguous. Possible matches: MyEnum.CAT, MyEnum.CATERPILLAR" in str(exc_info.value)


def test_choice_token_normalize_func():
    def normalize(text):
        return text.replace("_", "-")
    
    ctx = click.Context(click.Command("test"))
    ctx.token_normalize_func = normalize
    
    c = click.Choice(["foo-bar", "foo-baz"], partial_match=True)
    
    with pytest.raises(BadParameter) as exc_info:
        c.convert("foo_b", None, ctx)
    assert "'foo_b' is ambiguous. Possible matches: foo-bar, foo-baz" in str(exc_info.value)
    
    c2 = click.Choice(["foo-bar", "qux-quux"], partial_match=True)
    assert c2.convert("foo_b", None, ctx) == "foo-bar"


def test_choice_ambiguous_prefix_match_with_param_and_ctx():
    c = click.Choice(["cat", "caterpillar"], partial_match=True)
    param = click.Argument(["test"])
    ctx = click.Context(click.Command("test"))
    with pytest.raises(BadParameter) as exc_info:
        c.convert("ca", param, ctx)
    assert "'ca' is ambiguous. Possible matches: cat, caterpillar" in str(exc_info.value)
    assert exc_info.value.param == param
    assert exc_info.value.ctx == ctx

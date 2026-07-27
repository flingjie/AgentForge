import pytest
from formatter import format_template


def test_simple_substitution():
    result = format_template("Hello {name}", name="Alice")
    assert result == "Hello Alice"


def test_multiple_placeholders():
    result = format_template("{greet}, {name}!", greet="Hi", name="Bob")
    assert result == "Hi, Bob!"


def test_missing_key():
    with pytest.raises(KeyError):
        format_template("Hello {name}")


def test_no_placeholders():
    result = format_template("Hello World")
    assert result == "Hello World"


def test_adjacent_placeholders():
    result = format_template("{a}{b}", a="x", b="y")
    assert result == "xy"

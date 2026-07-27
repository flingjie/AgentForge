import pytest
from parser import parse_json


def test_simple_object():
    result = parse_json('{"name": "Alice", "age": 30}')
    assert result == {"name": "Alice", "age": 30}


def test_empty_object():
    result = parse_json('{}')
    assert result == {}


def test_invalid_json():
    with pytest.raises(ValueError):
        parse_json('not json')


def test_single_key():
    result = parse_json('{"key": "value"}')
    assert result == {"key": "value"}


def test_string_with_whitespace():
    result = parse_json('  {"a": "b"}  ')
    assert result == {"a": "b"}

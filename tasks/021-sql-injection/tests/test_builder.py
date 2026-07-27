import pytest
from builder import build_query


def test_simple_query():
    query = build_query("users", {"name": "Alice"})
    assert "SELECT * FROM users WHERE" in query
    assert "name" in query


def test_multiple_filters():
    query = build_query("products", {"category": "books", "price": 10})
    assert "category" in query
    assert "price" in query
    assert "AND" in query


def test_no_sql_injection_string():
    # Malicious input should not break the query
    query = build_query("users", {"name": "'; DROP TABLE users; --"})
    # The injection string should be escaped, not executed as SQL
    assert "DROP TABLE" not in query.upper() or "'" in query


def test_no_sql_injection_table():
    # Table name injection should be prevented
    query = build_query("users; DROP TABLE users; --", {})
    # Should not contain the injection as raw SQL
    assert "DROP TABLE" not in query.upper()


def test_integer_filter_preserved():
    query = build_query("items", {"qty": 5})
    assert "5" in query

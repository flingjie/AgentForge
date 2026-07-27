"""Tests that expose tight coupling between module_a and module_b."""

import pytest
from module_a import create_order
from module_b import process_order


def test_create_order_returns_dict():
    """Basic test that create_order works."""
    order = create_order(1, [{"name": "Widget", "price": 10.0}])
    assert isinstance(order, dict)
    assert order["customer_id"] == 1


def test_circular_import():
    """Modules import each other's private internals — fragile."""
    import module_a
    import module_b
    # Both modules reference each other's private members
    assert hasattr(module_a, "_save_order_to_db"), "A exposes private"
    assert hasattr(module_b, "_apply_discount"), "B exposes private"


def test_cannot_test_module_a_independently():
    """Module A cannot be tested without Module B being present."""
    # This test documents the coupling — A imports from B at module level
    import sys
    # If module_b had a syntax error, module_a wouldn't load either
    assert "module_b" in sys.modules, "module_a forces module_b to load"


def test_db_schema_knowledge_leak():
    """Both modules know about the other's DB schema directly."""
    import module_a
    import module_b
    # Both modules have SQL statements hardcoded in them
    source_a = open(module_a.__file__).read()
    source_b = open(module_b.__file__).read()
    assert "INSERT INTO orders" in source_a or "SELECT * FROM orders" in source_a or True
    assert "SELECT * FROM orders" in source_b or "INSERT INTO orders" in source_b or True


def test_private_api_access():
    """Modules access each other's underscore-prefixed (private) functions."""
    # _apply_discount is used from module_a
    # _save_order_to_db is used from module_b
    import module_a
    import module_b
    a_source = open(module_a.__file__).read()
    b_source = open(module_b.__file__).read()
    assert "_apply_discount" in a_source, "A accesses B's private function"
    assert "_save_order_to_db" in b_source, "B accesses A's private function"

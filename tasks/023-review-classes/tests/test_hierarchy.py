"""Tests for the shape hierarchy.

These tests document the current behavior, including the issues.
When fixed, all tests should pass with the corrected implementation.
"""

import math
import pytest
from hierarchy import Rectangle, Square, Circle, Shape


def test_rectangle_area():
    r = Rectangle(4, 5)
    assert r.area() == 20


def test_rectangle_perimeter():
    r = Rectangle(4, 5)
    assert r.perimeter() == 18


def test_square_area():
    s = Square(4)
    assert s.area() == 16


def test_circle_area():
    c = Circle(3)
    assert c.area() == pytest.approx(math.pi * 9)


def test_lsp_violation():
    """A Square behaves differently from Rectangle when mutated — LSP violation."""
    r = Rectangle(4, 5)
    s = Square(4)

    # Both should accept set_width
    r.width = 10
    s.set_width(10)

    # After setting width=10 on a square, height should also be 10 (LSP issue)
    # This test documents the behavioral difference from Rectangle
    assert s.width == s.height, "Square should maintain equal sides"


def test_circle_volume_misleading():
    """Circle.volume() returns sphere volume, which is misleading."""
    c = Circle(3)
    volume = c.volume()
    assert volume > 0, "Circle reports non-zero volume — conceptually wrong"

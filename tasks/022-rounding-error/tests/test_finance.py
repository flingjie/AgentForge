import pytest
from finance import calculate_interest


def test_simple_interest():
    result = calculate_interest(100, 0.05, 1)
    assert result == 105.00


def test_multiple_years():
    result = calculate_interest(1000, 0.10, 3)
    assert result == 1331.00  # 1000 * 1.1^3


def test_no_rounding_error():
    # This case exposes floating point precision bugs
    result = calculate_interest(0.10, 0.05, 1)
    # Correct: 0.10 * 1.05 = 0.105, rounded to 0.10 or 0.11
    # Should NOT give 0.10500000000000001
    assert result == 0.11 or result == 0.10


def test_zero_interest():
    result = calculate_interest(500, 0, 5)
    assert result == 500.00


def test_large_values():
    result = calculate_interest(1_000_000, 0.03, 10)
    assert isinstance(result, float) or isinstance(result, int)
    assert result > 1_000_000

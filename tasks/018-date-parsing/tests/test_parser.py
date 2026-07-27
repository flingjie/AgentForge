import pytest
from datetime import datetime, timezone
from parser import parse_date


def test_utc_string():
    dt = parse_date("2024-01-01T12:00:00Z")
    assert dt == datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def test_positive_offset_converts_to_utc():
    dt = parse_date("2024-01-01T12:00:00+05:00")
    assert dt.hour == 7  # 12:00 +05:00 = 07:00 UTC
    assert dt.tzinfo is not None


def test_negative_offset_converts_to_utc():
    dt = parse_date("2024-01-01T06:00:00-05:00")
    assert dt.hour == 11  # 06:00 -05:00 = 11:00 UTC
    assert dt.tzinfo is not None


def test_date_only():
    dt = parse_date("2024-01-01")
    assert dt == datetime(2024, 1, 1)


def test_naive_datetime():
    dt = parse_date("2024-06-15T14:30:00")
    assert dt == datetime(2024, 6, 15, 14, 30, 0)

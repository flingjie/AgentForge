from process import process_numbers
import tempfile
from pathlib import Path

def test_process_positive():
    assert process_numbers([1, 2, 3]) == 14  # 1+4+9

def test_process_with_negatives():
    # Current buggy behavior: squares -2 to 4, includes it
    # Correct behavior: -2 should be filtered out, result should be 1+4+9=14
    # This test documents the BUG
    result = process_numbers([1, -2, 2, 3])
    # Buggy code returns 18 (1+4 squaring -2, +4, +9)
    # Correct code should return 14 (1+4+9, skipping -2)
    raise AssertionError("This test reveals the bug: negative numbers are squared before filtering")

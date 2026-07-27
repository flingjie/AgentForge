#!/usr/bin/env python3
"""Test script to verify the fixed process.py"""

from process import process_numbers, load_and_process

# Test process_numbers
print("Testing process_numbers with: [-3, -2, -1, 0, 1, 2, 3]")
result = process_numbers([-3, -2, -1, 0, 1, 2, 3])
print(f"Result: {result}")
print(f"Expected: 14 (1² + 2² + 3² = 1 + 4 + 9 = 14)")
print(f"Pass: {result == 14}")

# Test with all negatives
print("\nTesting process_numbers with: [-5, -4, -3]")
result = process_numbers([-5, -4, -3])
print(f"Result: {result}")
print(f"Expected: 0 (no positive numbers)")
print(f"Pass: {result == 0}")

# Test with mixed values including zero
print("\nTesting process_numbers with: [0, 0, 0]")
result = process_numbers([0, 0, 0])
print(f"Result: {result}")
print(f"Expected: 0 (zero is not positive)")
print(f"Pass: {result == 0}")

# Test load_and_process with a temp file
print("\nTesting load_and_process...")
with open('/tmp/test_numbers.txt', 'w') as f:
    f.write("-5\n")
    f.write("3\n")
    f.write("0\n")
    f.write("4\n")
    f.write("-2\n")
    f.write("1\n")

result = load_and_process('/tmp/test_numbers.txt')
print(f"Result: {result}")
print(f"Expected: 26 (3² + 4² + 1² = 9 + 16 + 1 = 26)")
print(f"Pass: {result == 26}")

print("\nAll tests completed!")

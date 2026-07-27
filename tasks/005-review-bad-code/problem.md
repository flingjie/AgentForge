# Review: Data Processing Module

Review `process.py` for bugs, inefficiencies, and code quality issues.
List all problems you find. The module is supposed to read a list of numbers,
filter out negatives, square the remaining ones, and return the sum.

There are at least 3 issues to find:
1. A logic bug (squares before filtering, including negative squares as positive)
2. An efficiency issue (reads entire file into memory unnecessarily)
3. A code quality issue (no type hints, no docstring)

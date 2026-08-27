# Task Spec: Review Data Processing Module

## Known Issues

1. Logic bug: `process_numbers` squares each value before checking its sign, so negative inputs contribute positive squares instead of being filtered out.
2. Efficiency: `load_and_process` calls `f.readlines()`, loading the entire file into memory at once.
3. Code quality: `process.py` has no type hints and no docstrings.

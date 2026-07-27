# Memory Leak in Recursive Function

The `recursive.py` module has a `flatten(nested_list: list) -> list` function that
recursively flattens nested lists but leaks memory. Each recursive call creates new
lists without releasing intermediate results. For deeply nested lists, this causes
excessive memory usage.

Fix the function to use O(n) memory instead of O(n*depth).

# Broken Sort

The `sort.py` module has a `stable_sort(items, key)` function that is supposed to
perform a stable sort but is actually unstable. Elements with equal keys sometimes
swap order, which violates the stability guarantee.

Fix the sort to maintain the original order of elements with equal keys.

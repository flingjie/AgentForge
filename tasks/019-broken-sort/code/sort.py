def stable_sort(items: list, key=None) -> list:
    # BUG: uses sorted() which is stable — BUT it sorts by item value first,
    #      then by key, losing the original positional ordering for equal keys
    if key is None:
        return sorted(items)
    result = list(items)
    # BUG: simplified bubble sort that doesn't maintain stability
    #      because it swaps based on key equality, not position
    n = len(result)
    for i in range(n):
        for j in range(0, n - i - 1):
            if key(result[j]) > key(result[j + 1]):
                result[j], result[j + 1] = result[j + 1], result[j]
    return result

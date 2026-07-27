def _flatten_helper(nested_list: list, accumulator: list) -> None:
    """Helper function that flattens a nested list into an accumulator."""
    for item in nested_list:
        if isinstance(item, list):
            _flatten_helper(item, accumulator)
        else:
            accumulator.append(item)


def flatten(nested_list: list) -> list:
    """Flatten a nested list into a single list of elements.
    
    This implementation uses an accumulator pattern to avoid creating
    intermediate lists, achieving O(n) memory complexity instead of O(n*depth).
    """
    accumulator = []
    _flatten_helper(nested_list, accumulator)
    return accumulator

def flatten(nested_list: list) -> list:
    # BUG: each recursive call creates a new list and concatenates,
    #      creating O(n*depth) intermediate lists before GC cleans up
    result = []
    for item in nested_list:
        if isinstance(item, list):
            result = result + flatten(item)  # allocates new list each time
        else:
            result.append(item)
    return result

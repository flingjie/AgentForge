from recursive import flatten


def test_flat_list():
    assert flatten([1, 2, 3]) == [1, 2, 3]


def test_simple_nested():
    assert flatten([1, [2, 3], 4]) == [1, 2, 3, 4]


def test_deeply_nested():
    assert flatten([1, [2, [3, [4]]]]) == [1, 2, 3, 4]


def test_empty():
    assert flatten([]) == []


def test_empty_nested():
    assert flatten([[], [[], []]]) == []


def test_mixed_types():
    assert flatten(["a", ["b", ["c"]]]) == ["a", "b", "c"]

from sort import stable_sort


def test_basic_numeric():
    items = [3, 1, 4, 1, 5]
    result = stable_sort(items)
    assert result == [1, 1, 3, 4, 5]


def test_sort_by_key():
    items = ["aaa", "b", "cc"]
    result = stable_sort(items, key=len)
    assert result == ["b", "cc", "aaa"]


def test_stability():
    # Items with same key should preserve original order
    items = [
        ("A", 2),
        ("B", 1),
        ("C", 2),
        ("D", 1),
    ]
    result = stable_sort(items, key=lambda x: x[1])
    # B should come before D (both key=1)
    # A should come before C (both key=2)
    keys = [r[1] for r in result]
    assert keys == [1, 1, 2, 2]
    assert result[0][0] == "B"
    assert result[1][0] == "D"
    assert result[2][0] == "A"
    assert result[3][0] == "C"


def test_empty():
    assert stable_sort([]) == []


def test_single_element():
    assert stable_sort([42]) == [42]

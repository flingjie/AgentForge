from paginate import get_page, total_pages


def test_first_page():
    items = list(range(10))
    result = get_page(items, 0, 3)
    assert result == [0, 1, 2]


def test_last_page():
    items = list(range(10))
    result = get_page(items, 3, 3)
    assert result == [9]


def test_total_pages_inexact():
    items = list(range(10))
    assert total_pages(items, 3) == 4


def test_total_pages_exact():
    items = list(range(9))
    assert total_pages(items, 3) == 3


def test_empty_list():
    assert get_page([], 0, 10) == []
    assert total_pages([], 10) == 0

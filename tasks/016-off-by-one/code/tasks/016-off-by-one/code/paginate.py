def get_page(items: list, page_num: int, page_size: int) -> list:
    # BUG: off-by-one — last page is calculated incorrectly
    start = page_num * page_size
    end = start + page_size
    return items[start:end]


def total_pages(items: list, page_size: int) -> int:
    # BUG: doesn't handle exact division correctly
    return len(items) // page_size

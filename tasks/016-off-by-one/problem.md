# Off-by-One in Pagination

The `paginate.py` module has an off-by-one error in its page calculation.
`get_page(items, page_num, page_size)` returns wrong items for the last page.
Fix the bug.

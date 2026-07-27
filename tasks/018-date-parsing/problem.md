# Date Parsing Timezone Bug

The `parser.py` module has a `parse_date(date_str: str) -> datetime` function
that parses ISO 8601 date strings but incorrectly handles timezone offsets.
It ignores the offset entirely, treating all times as UTC even when they are not.

Fix the parser so it correctly converts all input to UTC.

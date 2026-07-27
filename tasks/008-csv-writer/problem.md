# CSV Writer

Implement `write_csv(rows: list[list], filename: str) -> None` in `writer.py`
that writes a list of rows to a CSV file.

Each row is a list of values (strings or numbers). Values containing commas,
double-quotes, or newlines must be properly escaped using CSV quoting rules
(enclose in double-quotes, escape inner double-quotes by doubling them).

Do NOT use the built-in `csv` module.

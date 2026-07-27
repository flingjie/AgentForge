# SQL Injection in Query Builder

The `builder.py` module has a `build_query(table: str, filters: dict) -> str` function
that builds SQL SELECT queries. It concatenates user input directly into the query
string, making it vulnerable to SQL injection attacks.

Fix the function by properly escaping or parameterizing the inputs.

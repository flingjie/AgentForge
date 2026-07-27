def build_query(table: str, filters: dict) -> str:
    # BUG: directly interpolates user input into SQL string
    #      this allows SQL injection via filter values and table name
    query = f"SELECT * FROM {table} WHERE "
    conditions = []
    for col, val in filters.items():
        if isinstance(val, str):
            # BUG: no escaping of single quotes
            conditions.append(f"{col} = '{val}'")
        else:
            conditions.append(f"{col} = {val}")
    query += " AND ".join(conditions)
    return query

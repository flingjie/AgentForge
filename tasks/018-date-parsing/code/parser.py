from datetime import datetime


def parse_date(date_str: str) -> datetime:
    # BUG: ignores timezone offset, treats everything as UTC
    # "2024-01-01T12:00:00+05:00" should be 07:00 UTC, not 12:00 UTC
    if "T" not in date_str:
        return datetime.fromisoformat(date_str)
    # strip timezone info and parse as naive datetime
    if "+" in date_str:
        date_str = date_str.split("+")[0]
    elif "Z" in date_str:
        date_str = date_str.replace("Z", "")
    return datetime.fromisoformat(date_str)

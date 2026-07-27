from datetime import datetime, timezone, timedelta


def parse_date(date_str: str) -> datetime:
    # Handle Z suffix (UTC)
    if date_str.endswith("Z"):
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc)
    
    # Handle timezone offset
    if "+" in date_str or (date_str.count("-") > 2):
        # Find the position of timezone offset
        if "+" in date_str:
            parts = date_str.split("+")
            base_str = parts[0]
            offset_str = "+" + parts[1]
        else:
            # Handle negative offset (after the date part)
            # Find where the timezone offset starts (after the time part)
            idx = date_str.rfind("-")
            if idx > 10:  # Make sure it's not a date separator
                base_str = date_str[:idx]
                offset_str = date_str[idx:]
            else:
                base_str = date_str
                offset_str = None
        
        if offset_str:
            # Parse base datetime without timezone
            dt = datetime.fromisoformat(base_str)
            # Parse offset
            sign = 1 if offset_str[0] == "+" else -1
            hours, minutes = map(int, offset_str[1:].split(":"))
            offset = timedelta(hours=hours, minutes=minutes)
            
            # Create timezone-aware datetime and convert to UTC
            from_ZONE = timezone(offset * sign)
            dt = dt.replace(tzinfo=from_ZONE)
            return dt.astimezone(timezone.utc)
    
    # No timezone info, return naive datetime
    return datetime.fromisoformat(date_str)

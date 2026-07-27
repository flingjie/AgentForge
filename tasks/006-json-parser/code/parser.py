def parse_json(s: str) -> dict:
    """Parse a JSON string and return a dict with string keys and string/int values."""
    if not s:
        raise ValueError("Empty input")
    
    # Strip whitespace
    s = s.strip()
    
    if not s:
        raise ValueError("Empty input")
    
    # Must start with { and end with }
    if s[0] != '{' or s[-1] != '}':
        raise ValueError("Invalid JSON: must start with '{' and end with '}'")
    
    # Get content between braces
    content = s[1:-1].strip()
    
    # Empty object
    if not content:
        return {}
    
    result = {}
    i = 0
    n = len(content)
    
    while i < n:
        # Skip whitespace
        while i < n and content[i].isspace():
            i += 1
        
        if i >= n:
            break
        
        # Parse key (must be quoted string)
        if content[i] != '"':
            raise ValueError("Invalid JSON: key must be a quoted string")
        
        key, i = _parse_string(content, i)
        
        # Skip whitespace
        while i < n and content[i].isspace():
            i += 1
        
        # Must have colon
        if i >= n or content[i] != ':':
            raise ValueError("Invalid JSON: missing colon after key")
        i += 1
        
        # Skip whitespace after colon
        while i < n and content[i].isspace():
            i += 1
        
        if i >= n:
            raise ValueError("Invalid JSON: missing value after colon")
        
        # Parse value (string or integer)
        if content[i] == '"':
            value, i = _parse_string(content, i)
        elif content[i] == '-' or content[i].isdigit():
            value, i = _parse_integer(content, i)
        else:
            raise ValueError(f"Invalid JSON: unexpected character at position {i}")
        
        # Check for duplicate key
        if key in result:
            raise ValueError(f"Invalid JSON: duplicate key '{key}'")
        
        result[key] = value
        
        # Skip whitespace
        while i < n and content[i].isspace():
            i += 1
        
        if i >= n:
            break
        
        # Must have comma or be at end
        if content[i] == ',':
            i += 1
            # Skip whitespace after comma
            while i < n and content[i].isspace():
                i += 1
        elif content[i] == '}':
            break
        else:
            raise ValueError(f"Invalid JSON: expected ',' or '}}' at position {i}")
    
    return result


def _parse_string(s: str, i: int) -> tuple:
    """Parse a quoted string starting at index i, return (value, next_index)."""
    if s[i] != '"':
        raise ValueError("Expected quoted string")
    i += 1
    result = []
    while i < len(s) and s[i] != '"':
        result.append(s[i])
        i += 1
    if i >= len(s):
        raise ValueError("Unterminated string")
    i += 1  # Skip closing quote
    return ''.join(result), i


def _parse_integer(s: str, i: int) -> tuple:
    """Parse an integer starting at index i, return (value, next_index)."""
    start = i
    if s[i] == '-':
        i += 1
    while i < len(s) and s[i].isdigit():
        i += 1
    if i == start or (i == start + 1 and s[start] == '-'):
        raise ValueError("Invalid integer")
    return int(s[start:i]), i

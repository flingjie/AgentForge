import re


def format_template(template: str, **kwargs) -> str:
    # Find all {key} placeholders using regex
    pattern = r'\{([^}]+)\}'
    
    def replace_placeholder(match):
        key = match.group(1)
        if key not in kwargs:
            raise KeyError(f"Key '{key}' not found")
        return str(kwargs[key])
    
    return re.sub(pattern, replace_placeholder, template)

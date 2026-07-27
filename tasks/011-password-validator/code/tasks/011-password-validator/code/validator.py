def validate_password(password: str) -> dict:
    errors = []
    
    # Check length >= 8 characters
    if len(password) < 8:
        errors.append("Password must be at least 8 characters long")
    
    # Contains uppercase letter
    if not any(c.isupper() for c in password):
        errors.append("Password must contain at least one uppercase letter")
    
    # Contains lowercase letter
    if not any(c.islower() for c in password):
        errors.append("Password must contain at least one lowercase letter")
    
    # Contains digit
    if not any(c.isdigit() for c in password):
        errors.append("Password must contain at least one digit")
    
    # Calculate score (0-4) based on how many criteria are met
    score = 4 - len(errors)
    
    # Return dict with "valid", "score", and "errors" keys
    return {
        "valid": len(errors) == 0,
        "score": score,
        "errors": errors
    }

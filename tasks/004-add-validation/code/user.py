def create_user(email: str, age: int) -> dict:
    # Validate email: must contain '@' and '.'
    if '@' not in email or '.' not in email:
        raise ValueError("Invalid email")
    
    # Validate age: must be a positive integer ≤ 150
    if not isinstance(age, int) or age <= 0 or age > 150:
        raise ValueError("Invalid age")
    
    return {"email": email, "age": age, "created": True}

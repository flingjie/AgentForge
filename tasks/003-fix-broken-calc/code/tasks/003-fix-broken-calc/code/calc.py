def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    # Fixed: now returns product instead of sum
    return a * b

def divide(a, b):
    # Fixed: handle division by zero
    if b == 0:
        raise ZeroDivisionError("Cannot divide by zero")
    return a / b

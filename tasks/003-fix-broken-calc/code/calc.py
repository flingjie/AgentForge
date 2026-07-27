def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    # Fixed: returns product instead of sum
    return a * b

def divide(a, b):
    # Fixed: handles division by zero
    if b == 0:
        raise ZeroDivisionError("Cannot divide by zero")
    return a / b

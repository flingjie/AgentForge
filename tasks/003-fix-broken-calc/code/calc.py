def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    # BUG: returns sum instead of product
    return a + b

def divide(a, b):
    # BUG: crashes on division by zero
    return a / b

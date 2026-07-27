# Rounding Error in Financial Calculation

The `finance.py` module has a `calculate_interest(principal, rate, years)` function
that computes compound interest. It uses floating-point math that produces incorrect
rounding for financial calculations (e.g., half-cent rounding errors).

Fix the function to use proper decimal arithmetic for accurate financial rounding.

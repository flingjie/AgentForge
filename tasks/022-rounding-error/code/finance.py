def calculate_interest(principal: float, rate: float, years: int) -> float:
    # BUG: uses float math that produces rounding errors in financial calculations
    # e.g., calculate_interest(0.10, 0.05, 1) may give 0.10500000000000001 instead of 0.11
    amount = principal * (1 + rate) ** years
    # BUG: rounds half up incorrectly — bank rounding should be used
    return round(amount, 2)

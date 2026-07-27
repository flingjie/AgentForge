def process_numbers(data):
    """Process a list of numbers by filtering negatives and squaring positives.
    
    Args:
        data: List of integers to process
        
    Returns:
        Sum of squares of all positive numbers
    """
    result = 0
    for x in data:
        # check if positive first, then square
        if x > 0:
            squared = x * x
            result = result + squared
    return result


def load_and_process(filename: str) -> int:
    """Load numbers from file and process them.
    
    Args:
        filename: Path to the file containing numbers (one per line)
        
    Returns:
        Sum of squares of all positive numbers from the file
    """
    result = 0
    with open(filename, 'r') as f:
        for line in f:
            num = int(line.strip())
            if num > 0:
                result += num * num
    return result

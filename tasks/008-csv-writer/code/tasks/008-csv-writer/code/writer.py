def write_csv(rows: list[list], filename: str) -> None:
    """Write a list of rows to a CSV file with proper escaping."""
    
    def escape_value(value) -> str:
        """Escape a single value according to CSV rules."""
        # Convert to string if needed
        s = str(value)
        
        # Check if the value needs to be quoted
        if ',' in s or '"' in s or '\n' in s:
            # Escape double quotes by doubling them
            s = s.replace('"', '""')
            # Enclose in double quotes
            s = f'"{s}"'
        
        return s
    
    # Process each row and join values with commas
    lines = []
    for row in rows:
        escaped_values = [escape_value(value) for value in row]
        line = ','.join(escaped_values)
        lines.append(line)
    
    # Write to file with newlines
    with open(filename, 'w') as f:
        for i, line in enumerate(lines):
            f.write(line)
            if i < len(lines) - 1:
                f.write('\n')

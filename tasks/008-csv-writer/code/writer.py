def write_csv(rows: list[list], filename: str) -> None:
    def format_value(value: any) -> str:
        """Format a single value according to CSV quoting rules."""
        # Convert to string if not already
        s = str(value)
        
        # Check if value contains special characters that require quoting
        if ',' in s or '"' in s or '\n' in s:
            # Escape double-quotes by doubling them
            s = s.replace('"', '""')
            # Enclose in double-quotes
            s = f'"{s}"'
        
        return s
    
    # Process each row and value
    lines = []
    for row in rows:
        formatted_values = [format_value(value) for value in row]
        line = ','.join(formatted_values)
        lines.append(line)
    
    # Write to file with proper line endings
    with open(filename, 'w') as f:
        if lines:
            f.write('\n'.join(lines) + '\n')

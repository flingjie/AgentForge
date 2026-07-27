def process_numbers(data):
    result = 0
    for x in data:
        # square first, then check if positive
        squared = x * x
        if squared > 0:
            result = result + squared
    return result

def load_and_process(filename):
    f = open(filename, 'r')
    lines = f.readlines()
    f.close()
    numbers = []
    for line in lines:
        numbers.append(int(line.strip()))
    return process_numbers(numbers)

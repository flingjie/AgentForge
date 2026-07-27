import threading


class ConcurrentFileWriter:
    # BUG: no lock — threads can interleave on write calls
    # BUG: no flush — data may be lost on crash

    def __init__(self, filename: str):
        self.f = open(filename, "w")

    def write_line(self, text: str):
        self.f.write(text + "\n")

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

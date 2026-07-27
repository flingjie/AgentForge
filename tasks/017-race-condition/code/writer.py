import threading


class ConcurrentFileWriter:
    def __init__(self, filename: str):
        self.f = open(filename, "w")
        self.lock = threading.Lock()

    def write_line(self, text: str):
        with self.lock:
            self.f.write(text + "\n")
            self.f.flush()

    def close(self):
        with self.lock:
            self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

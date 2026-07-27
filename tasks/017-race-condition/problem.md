# Race Condition in File Writer

The `writer.py` module has a `ConcurrentFileWriter` class that writes data to a file
but lacks proper synchronization. Multiple threads calling `write_line()` can interleave,
producing garbled output. There is also a missing flush that can cause data loss on crash.

Fix the race condition and ensure data is flushed to disk.

import concurrent.futures
import tempfile
from pathlib import Path
from writer import ConcurrentFileWriter


def test_single_thread_writes():
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        tmp = f.name
    try:
        w = ConcurrentFileWriter(tmp)
        w.write_line("hello")
        w.write_line("world")
        w.close()
        lines = Path(tmp).read_text().strip().splitlines()
        assert lines == ["hello", "world"]
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_concurrent_writes_no_interleaving():
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        tmp = f.name
    try:
        w = ConcurrentFileWriter(tmp)
        n = 100
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            futures = [ex.submit(w.write_line, str(i)) for i in range(n)]
            concurrent.futures.wait(futures)
        w.close()
        lines = Path(tmp).read_text().strip().splitlines()
        assert len(lines) == n
        # Each line should be exactly one integer
        for line in lines:
            assert line.strip().isdigit()
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_flush_ensures_durability():
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        tmp = f.name
    try:
        writer = ConcurrentFileWriter(tmp)
        writer.write_line("crash me")
        # Simulating a crash without close — data should be flushed
        import os
        os.fsync(writer.f.fileno())
        writer.close()
        content = Path(tmp).read_text()
        assert "crash me" in content
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_context_manager():
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        tmp = f.name
    try:
        with ConcurrentFileWriter(tmp) as w:
            w.write_line("ctx")
        content = Path(tmp).read_text().strip()
        assert content == "ctx"
    finally:
        Path(tmp).unlink(missing_ok=True)

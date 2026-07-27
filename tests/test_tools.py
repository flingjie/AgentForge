import os
import tempfile
from pathlib import Path
from agentforge.runtime.tools import read_file, write_file, run_shell, ToolError


def test_read_file_success():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("print('hello')")
        tmp = f.name
    try:
        result = read_file(tmp)
        assert "print('hello')" in result
    finally:
        Path(tmp).unlink()


def test_read_file_not_found():
    try:
        read_file("/nonexistent/path.txt")
        assert False, "should have raised"
    except ToolError as e:
        assert "not found" in str(e)


def test_write_file():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "out.txt"
        result = write_file(str(p), "hello world")
        assert "hello world" in Path(tmp).joinpath("out.txt").read_text()
        assert "Wrote" in result


def test_run_shell():
    result = run_shell("echo hello && echo world", cwd="/tmp")
    assert "hello" in result
    assert "world" in result


def test_run_shell_error():
    result = run_shell("cat /nonexistent_file_xyz 2>&1", cwd="/tmp")
    assert "No such file" in result or "cannot open" in result.lower() or "nonexistent" in result.lower()

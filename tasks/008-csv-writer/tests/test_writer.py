import tempfile
from pathlib import Path
from writer import write_csv


def test_simple_rows():
    rows = [["name", "age"], ["Alice", "30"], ["Bob", "25"]]
    with tempfile.NamedTemporaryFile(mode="r", suffix=".csv", delete=False) as f:
        tmp = f.name
    try:
        write_csv(rows, tmp)
        content = Path(tmp).read_text()
        assert "Alice,30" in content
        assert "Bob,25" in content
        assert content.count("\n") == 3
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_commas_are_escaped():
    rows = [["a,b", "c"]]
    with tempfile.NamedTemporaryFile(mode="r", suffix=".csv", delete=False) as f:
        tmp = f.name
    try:
        write_csv(rows, tmp)
        content = Path(tmp).read_text().strip()
        assert content == '"a,b",c'
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_double_quotes_escaped():
    rows = [['say "hello"', "world"]]
    with tempfile.NamedTemporaryFile(mode="r", suffix=".csv", delete=False) as f:
        tmp = f.name
    try:
        write_csv(rows, tmp)
        content = Path(tmp).read_text().strip()
        assert content == '"say ""hello""",world'
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_empty_rows():
    with tempfile.NamedTemporaryFile(mode="r", suffix=".csv", delete=False) as f:
        tmp = f.name
    try:
        write_csv([], tmp)
        content = Path(tmp).read_text().strip()
        assert content == ""
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_numeric_values():
    rows = [["value"], [1], [2.5]]
    with tempfile.NamedTemporaryFile(mode="r", suffix=".csv", delete=False) as f:
        tmp = f.name
    try:
        write_csv(rows, tmp)
        content = Path(tmp).read_text()
        assert "1" in content
        assert "2.5" in content
    finally:
        Path(tmp).unlink(missing_ok=True)

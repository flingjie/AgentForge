import json
import os
import tempfile
from pathlib import Path
from loader import load_config


def _write_json(path, data):
    Path(path).write_text(json.dumps(data))


def test_load_single_json():
    with tempfile.TemporaryDirectory() as td:
        _write_json(f"{td}/config.json", {"db": "localhost"})
        result = load_config([f"{td}/config.json"])
        assert result == {"db": "localhost"}


def test_merge_multiple_files():
    with tempfile.TemporaryDirectory() as td:
        _write_json(f"{td}/base.json", {"db": "localhost", "port": 5432})
        _write_json(f"{td}/override.json", {"port": 8080})
        result = load_config([f"{td}/base.json", f"{td}/override.json"])
        assert result["db"] == "localhost"
        assert result["port"] == 8080


def test_environment_override():
    with tempfile.TemporaryDirectory() as td:
        _write_json(f"{td}/config.json", {"host": "localhost", "debug": False})
        _write_json(f"{td}/config-production.json", {"host": "prod.example.com"})
        old = os.environ.get("ENVIRONMENT")
        os.environ["ENVIRONMENT"] = "production"
        try:
            result = load_config([f"{td}/config.json"])
            assert result["host"] == "prod.example.com"
            assert result["debug"] is False
        finally:
            if old is None:
                del os.environ["ENVIRONMENT"]
            else:
                os.environ["ENVIRONMENT"] = old


def test_empty_file_list():
    result = load_config([])
    assert result == {}


def test_nonexistent_file():
    result = load_config(["/nonexistent/config.json"])
    assert result == {}

import tempfile
from pathlib import Path
from agentforge.trajectory.snapshot import snapshot_tree, compute_final_diff, snapshot_workspace


def test_snapshot_tree_skips_cache_dirs():
    with tempfile.TemporaryDirectory() as tmp:
        code = Path(tmp) / "code"
        (code / "__pycache__").mkdir(parents=True)
        (code / "__pycache__" / "x.pyc").write_text("junk")
        (code / "app.py").write_text("print('hi')\n")
        snap = snapshot_tree(str(code))
        assert "app.py" in snap
        assert "__pycache__/x.pyc" not in snap


def test_compute_final_diff_detects_change_and_tests_changed():
    before = {"code/a.py": "def f():\n    return 1\n"}
    after = {"code/a.py": "def f():\n    return 2\n", "tests/test_a.py": "def test(): assert True\n"}
    diff = compute_final_diff(before, after)
    assert set(diff["changed_files"]) == {"code/a.py", "tests/test_a.py"}
    assert diff["tests_changed"] is True
    assert diff["additions"] >= 1
    assert diff["deletions"] >= 1


def test_compute_final_diff_no_changes():
    before = {"code/a.py": "def f(): return 1\n"}
    after = {"code/a.py": "def f(): return 1\n"}
    diff = compute_final_diff(before, after)
    assert diff["changed_files"] == []
    assert diff["tests_changed"] is False


def test_snapshot_workspace_includes_tests_and_detects_test_change():
    with tempfile.TemporaryDirectory() as tmp:
        code = Path(tmp) / "code"
        tests = Path(tmp) / "tests"
        code.mkdir()
        tests.mkdir()
        (code / "app.py").write_text("def f(): return 1\n")
        (tests / "test_app.py").write_text("def test(): assert True\n")
        before = snapshot_workspace(str(code), str(tests))
        assert "code/app.py" in before
        assert "tests/test_app.py" in before
        (tests / "test_app.py").write_text("def test(): assert False\n")
        after = snapshot_workspace(str(code), str(tests))
        diff = compute_final_diff(before, after)
        assert diff["tests_changed"] is True
        assert "tests/test_app.py" in diff["changed_files"]


def test_compute_final_diff_additions_only():
    before = {}
    after = {"code/a.py": "def f(): return 1\n"}
    diff = compute_final_diff(before, after)
    assert diff["changed_files"] == ["code/a.py"]
    assert diff["additions"] >= 1
    assert diff["deletions"] == 0


def test_compute_final_diff_deletions_only():
    before = {"code/a.py": "def f(): return 1\n"}
    after = {}
    diff = compute_final_diff(before, after)
    assert diff["changed_files"] == ["code/a.py"]
    assert diff["deletions"] >= 1
    assert diff["additions"] == 0

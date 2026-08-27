import tempfile
from pathlib import Path
from agentforge.trajectory.snapshot import snapshot_tree, compute_final_diff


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

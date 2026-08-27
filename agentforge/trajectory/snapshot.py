"""Directory snapshotting and diff computation for trajectory terminal state.

Captures the contents of a code directory before and after an agent run so
the recorder can store a unified content diff. This diff lets reflection (and
later, humans and task generators) distinguish "the agent fixed the right
thing" from "the agent gamed the tests".
"""

import difflib
from pathlib import Path

_SKIP_DIRS = {"__pycache__", ".pytest_cache"}


def snapshot_tree(root: str) -> dict[str, str]:
    """Return a {relative_path: file_content} map for text files under root."""
    root_path = Path(root)
    snapshot: dict[str, str] = {}
    if not root_path.exists():
        return snapshot
    for p in sorted(root_path.rglob("*")):
        if not p.is_file():
            continue
        if any(part in _SKIP_DIRS for part in p.relative_to(root_path).parts):
            continue
        try:
            snapshot[str(p.relative_to(root_path))] = p.read_text()
        except (UnicodeDecodeError, OSError):
            # Skip binary or unreadable files
            continue
    return snapshot


def snapshot_workspace(code_dir: str, tests_dir: str) -> dict[str, str]:
    """Snapshot code/ and tests/ trees with key prefixes for diffing.

    Keys are `code/<relpath>` and `tests/<relpath>` so that compute_final_diff
    can tell test-file changes apart from implementation changes.
    """
    code = {f"code/{k}": v for k, v in snapshot_tree(code_dir).items()}
    tests = {f"tests/{k}": v for k, v in snapshot_tree(tests_dir).items()}
    return {**code, **tests}


def compute_final_diff(before: dict[str, str], after: dict[str, str]) -> dict:
    """Compute a unified content diff between two directory snapshots."""
    all_paths = sorted(set(before) | set(after))
    changed = [p for p in all_paths if before.get(p) != after.get(p)]
    unified_lines: list[str] = []
    additions = 0
    deletions = 0
    for path in changed:
        before_lines = (before.get(path) or "").splitlines(keepends=True)
        after_lines = (after.get(path) or "").splitlines(keepends=True)
        diff = list(difflib.unified_diff(
            before_lines, after_lines,
            fromfile=f"a/{path}", tofile=f"b/{path}",
        ))
        unified_lines.extend(diff)
        for line in diff:
            if line.startswith("+") and not line.startswith("+++"):
                additions += 1
            elif line.startswith("-") and not line.startswith("---"):
                deletions += 1
    tests_changed = any(p.startswith("tests/") for p in changed)
    return {
        "unified": "".join(unified_lines),
        "changed_files": changed,
        "tests_changed": tests_changed,
        "additions": additions,
        "deletions": deletions,
    }

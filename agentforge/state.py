"""Per-task state persistence — retains failure context across runs.

Stores lightweight failure summaries per task so the Planner can learn
from previous failures without requiring a full GEPA optimization round.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from agentforge.config import PROJECT_ROOT

STATE_DIR = PROJECT_ROOT / "data" / "state"
MAX_FAILURE_ENTRIES = 5


def ensure_state_dir():
    STATE_DIR.mkdir(parents=True, exist_ok=True)


def _state_path(task_slug: str) -> Path:
    return STATE_DIR / f"{task_slug}.json"


def load_state(task_slug: str) -> dict:
    """Load per-task state. Returns empty dict if no state exists."""
    path = _state_path(task_slug)
    if not path.exists():
        return {"task_slug": task_slug, "failures": [], "run_count": 0}
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return {"task_slug": task_slug, "failures": [], "run_count": 0}


def save_failure(task_slug: str, reason: str):
    """Record a failure for a task. Keeps at most MAX_FAILURE_ENTRIES."""
    ensure_state_dir()
    state = load_state(task_slug)
    state["run_count"] = state.get("run_count", 0) + 1
    state.setdefault("failures", []).append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "reason": reason[:500],
    })
    # Keep only the most recent failures
    if len(state["failures"]) > MAX_FAILURE_ENTRIES:
        state["failures"] = state["failures"][-MAX_FAILURE_ENTRIES:]
    _state_path(task_slug).write_text(json.dumps(state, indent=2, ensure_ascii=False))


def record_run(task_slug: str, passed: bool):
    """Update run count after a full run (pass or fail)."""
    ensure_state_dir()
    state = load_state(task_slug)
    state["run_count"] = state.get("run_count", 0) + 1
    # Clear failures on success
    if passed:
        state["failures"] = []
    _state_path(task_slug).write_text(json.dumps(state, indent=2, ensure_ascii=False))


def failure_context(task_slug: str) -> str:
    """Build a prompt fragment describing previous failures. Returns empty string if none."""
    state = load_state(task_slug)
    failures = state.get("failures", [])
    if not failures:
        return ""

    lines = [
        "\n## Previous Failures for This Task",
        "The following issues occurred in previous attempts. Avoid repeating them:\n",
    ]
    for f in failures[-3:]:  # last 3 only
        lines.append(f"- [{f['timestamp'][:10]}] {f['reason']}")
    return "\n".join(lines)


# --- Success Pattern Storage ---

MAX_SUCCESS_ENTRIES = 10


def save_success_pattern(task_slug: str, plan_summary: str, score: float):
    """Store a successful plan pattern for future reference."""
    ensure_state_dir()
    state = load_state(task_slug)
    state.setdefault("successes", []).append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "plan_summary": plan_summary[:500],
        "score": score,
    })
    if len(state["successes"]) > MAX_SUCCESS_ENTRIES:
        state["successes"] = state["successes"][-MAX_SUCCESS_ENTRIES:]
    _state_path(task_slug).write_text(json.dumps(state, indent=2, ensure_ascii=False))


def success_context(task_slug: str) -> str:
    """Build a prompt fragment describing previous successes. Returns empty string if none."""
    state = load_state(task_slug)
    successes = state.get("successes", [])
    if not successes:
        return ""

    best = max(successes, key=lambda s: s.get("score", 0))
    lines = [
        "\n## Previous Success for This Task",
        "The following approach worked in a previous run. Follow a similar pattern:\n",
        f"- Best score: {best['score']:.2f}",
        f"- Approach: {best['plan_summary'][:300]}",
    ]
    return "\n".join(lines)

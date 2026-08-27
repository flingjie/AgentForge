import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.gepa.reflection import ReflectionEngine

@pytest.mark.asyncio
async def test_analyze_single_trajectory():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({
            "root_cause": "Planner skipped reading tests",
            "category": "missing_context",
            "which_rule_violated": None,
            "suggested_fix": "Add read tests as first step",
        })))],
        usage=MagicMock(total_tokens=50),
    ))

    engine = ReflectionEngine(judge, "tasks")
    traj = {
        "task_id": "001",
        "planner": {"plan": "1. Add register function\n2. Test it"},
        "coder_steps": [
            {"step": 1, "tool": "write_file", "input": "app.py", "output_truncated": "Wrote 100 chars"}
        ],
        "tester": {"result": "fail"},
        "score": {"total": 0.2},
    }

    result = await engine.analyze(traj)
    assert result.category == "missing_context"
    assert result.task_id == "001"
    assert "test" in result.suggested_fix.lower()

@pytest.mark.asyncio
async def test_analyze_failures_too_few():
    judge = AsyncMock()
    engine = ReflectionEngine(judge, "tasks")
    # Only 2 failures — below threshold
    trajectories = [
        {"task_id": "001", "score": {"total": 0.2}},
        {"task_id": "002", "score": {"total": 0.3}},
    ]
    results = await engine.analyze_failures(trajectories)
    assert len(results) == 0


def test_format_diff_summary_empty():
    from agentforge.gepa.reflection import _format_diff_summary
    assert _format_diff_summary({}) == ""


def test_format_diff_summary_basic():
    from agentforge.gepa.reflection import _format_diff_summary
    fd = {
        "changed_files": ["code/a.py", "tests/test_a.py"],
        "additions": 2, "deletions": 1, "tests_changed": True,
        "unified": "--- a/code/a.py\n+++ b/code/a.py\n+def f(): pass\n",
    }
    out = _format_diff_summary(fd)
    assert "changed=2 files" in out
    assert "tests_changed=True" in out
    assert "+def f(): pass" in out


@pytest.mark.asyncio
async def test_analyze_non_agent_category():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({
            "root_cause": "The answer key is in problem.md",
            "category": "leakage",
            "which_rule_violated": None,
            "suggested_fix": "Move answer key to Task.md",
        })))],
        usage=MagicMock(total_tokens=50),
    ))
    engine = ReflectionEngine(judge, "tasks")
    traj = {
        "task_id": "005",
        "planner": {"plan": "1. read"},
        "coder_steps": [],
        "tester": {"result": "fail"},
        "score": {"total": 0.1},
        "final_diff": {"changed_files": [], "unified": "", "tests_changed": False},
    }
    result = await engine.analyze(traj)
    assert result.category == "leakage"


def test_format_diff_summary_truncates():
    from agentforge.gepa.reflection import _format_diff_summary
    fd = {
        "changed_files": ["code/a.py"],
        "additions": 1, "deletions": 0, "tests_changed": False,
        "unified": "+" * 2000,
    }
    out = _format_diff_summary(fd, max_chars=100)
    assert "... [diff truncated" in out

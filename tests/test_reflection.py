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

import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.gepa.pattern_mining import PatternMiner
from agentforge.types import Reflection

@pytest.mark.asyncio
async def test_mine_patterns():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({
            "patterns": [
                {
                    "name": "跳过上下文收集",
                    "frequency": 5,
                    "description": "Planner skips reading existing code before making changes",
                    "affected_task_ids": ["001", "003", "005", "007", "009"],
                }
            ]
        })))],
        usage=MagicMock(total_tokens=50),
    ))

    miner = PatternMiner(judge)
    reflections = [
        Reflection(task_id=str(i), root_cause="skipped reading", category="missing_context",
                   which_rule_violated=None, suggested_fix="read first")
        for i in range(5)
    ]

    patterns = await miner.mine(reflections)
    assert len(patterns) == 1
    assert patterns[0].name == "跳过上下文收集"
    assert patterns[0].frequency == 5

@pytest.mark.asyncio
async def test_mine_too_few_reflections():
    judge = AsyncMock()
    miner = PatternMiner(judge)
    patterns = await miner.mine([Reflection(task_id="1", root_cause="x", category="too_vague", which_rule_violated=None, suggested_fix="y")])
    assert len(patterns) == 0

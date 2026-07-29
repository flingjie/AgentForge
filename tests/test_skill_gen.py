import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.gepa.skill_gen import SkillGenerator
from agentforge.types import Skill, Pattern

SAMPLE_DIFF = json.dumps({
    "version": 2,
    "system_prompt_change": None,
    "rule_changes": [
        {
            "action": "add",
            "rule": "\"#3: Break work into small verifiable steps\"",
            "reason": "Pattern shows plans are too coarse-grained"
        },
        {
            "action": "add",
            "rule": "\"#4: Reproduce bugs before fixing them\"",
            "reason": "Pattern shows missing bug reproduction step"
        }
    ],
    "example_changes": []
})

@pytest.mark.asyncio
async def test_generate_skill():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=SAMPLE_DIFF))],
        usage=MagicMock(total_tokens=100),
    ))

    gen = SkillGenerator(judge)
    current = Skill(
        name="planner", version=1,
        system_prompt="You are a planner.",
        rules=["\"#1: Read test files first\"", "\"#2: Identify affected modules\""],
        examples=[{"task": "Add feature", "good_plan": "1. Read\n2. Code", "bad_plan": "1. Code"}]
    )
    patterns = [
        Pattern(name="跳过上下文", frequency=5, description="Skips reading existing code", affected_task_ids=["001", "003"])
    ]
    successes = [
        {"task_id": "002", "score": {"total": 0.9}, "planner": {"plan": "1. Read tests\n2. Modify\n3. Verify"}}
    ]

    new_skill = await gen.generate(current, patterns, successes)
    assert new_skill.version == 2
    assert len(new_skill.rules) == 4  # 2 original + 2 added
    # Rules should have been renumbered
    assert new_skill.rules[0].startswith("\"#1:")
    assert new_skill.rules[2].startswith("\"#3:")

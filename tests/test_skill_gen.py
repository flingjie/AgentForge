import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.gepa.skill_gen import SkillGenerator
from agentforge.types import Skill, Pattern

SAMPLE_GENERATED_YAML = """name: planner
version: 2
system_prompt: |
  You are a coding planner.
rules:
  - "Always read test files first"
  - "Identify affected modules before editing"
  - "Break work into small verifiable steps"
  - "Reproduce bugs before fixing them"
examples:
  - task: "Add feature"
    good_plan: |
      1. Read tests
      2. Read existing code
      3. Implement
    bad_plan: |
      1. Write code
"""

@pytest.mark.asyncio
async def test_generate_skill():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=SAMPLE_GENERATED_YAML))],
        usage=MagicMock(total_tokens=100),
    ))

    gen = SkillGenerator(judge)
    current = Skill(
        name="planner", version=1,
        system_prompt="You are a planner.",
        rules=["Read test files first", "Identify affected modules"],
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
    assert len(new_skill.rules) == 4
    assert "test files" in new_skill.rules[0].lower()

import tempfile
from pathlib import Path
from agentforge.skill_loader import load_skill, save_skill
from agentforge.types import Skill

SAMPLE_YAML = """
name: planner
version: 1
system_prompt: |
  You are a coding planner.
rules:
  - "Read all test files first"
  - "Identify affected modules"
examples:
  - task: "Add feature X"
    good_plan: |
      1. Read tests
      2. Read code
      3. Implement
    bad_plan: |
      1. Just write code
"""


def test_load_skill():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(SAMPLE_YAML)
        tmp_path = f.name

    try:
        skill = load_skill(tmp_path)
        assert skill.name == "planner"
        assert skill.version == 1
        assert len(skill.rules) == 2
        assert skill.rules[0] == "Read all test files first"
        assert len(skill.examples) == 1
        assert skill.examples[0]["task"] == "Add feature X"
    finally:
        Path(tmp_path).unlink()


def test_save_skill_roundtrip():
    skill = Skill(
        name="planner",
        version=2,
        system_prompt="You are a planner.",
        rules=["Rule A", "Rule B"],
        examples=[{"task": "T", "good_plan": "plan", "bad_plan": "bad"}]
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        tmp_path = f.name

    try:
        save_skill(skill, tmp_path)
        loaded = load_skill(tmp_path)
        assert loaded.name == skill.name
        assert loaded.version == skill.version
        assert loaded.rules == skill.rules
    finally:
        Path(tmp_path).unlink()

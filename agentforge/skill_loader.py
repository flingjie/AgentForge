import yaml
from pathlib import Path
from agentforge.types import Skill


def load_skill(path: str) -> Skill:
    with open(path, "r") as f:
        data = yaml.safe_load(f)
    return Skill(
        name=data["name"],
        version=data["version"],
        system_prompt=data["system_prompt"].strip(),
        rules=data.get("rules", []),
        examples=data.get("examples", [])
    )


def save_skill(skill: Skill, path: str) -> None:
    data = {
        "name": skill.name,
        "version": skill.version,
        "system_prompt": skill.system_prompt,
        "rules": skill.rules,
        "examples": skill.examples,
    }
    with open(path, "w") as f:
        yaml.safe_dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

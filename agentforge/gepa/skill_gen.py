import yaml
from openai import AsyncOpenAI
from agentforge.types import Skill, Pattern
from agentforge.skill_loader import save_skill
from agentforge.llm_utils import get_content

SKILL_GEN_PROMPT = """You are a skill engineer. Improve a Planner agent's skill based on
identified failure patterns and examples of successful trajectories.

Rules for improvement:
1. Each new rule MUST come from at least one failure pattern
2. Each new example MUST be based on a real trajectory (success or failure)
3. Do NOT exceed {max_rules} total rules
4. Keep the system_prompt largely the same — only tweak if patterns suggest it
5. Preserve existing rules that are NOT related to the failure patterns
6. If a rule is causing failures, remove or rewrite it

Output the COMPLETE updated skill as YAML with these exact keys:
name, version, system_prompt, rules, examples

```yaml
name: planner
version: {new_version}
system_prompt: |
  ...
rules:
  - "rule 1"
  - "rule 2"
examples:
  - task: "example task"
    good_plan: |
      ...
    bad_plan: |
      ...
```"""

class SkillGenerator:
    def __init__(self, client: AsyncOpenAI, model: str = "gpt-4o"):
        self.client = client
        self.model = model

    async def generate(
        self,
        current_skill: Skill,
        patterns: list[Pattern],
        success_trajectories: list[dict],
        max_rules: int = 8,
    ) -> Skill:
        new_version = current_skill.version + 1

        patterns_text = "\n".join(
            f"- {p.name} (frequency={p.frequency}): {p.description}"
            for p in patterns
        )

        successes_text = "\n\n".join(
            f"Task {t['task_id']} (score={t['score']['total']:.2f}):\n{t.get('planner', {}).get('plan', 'N/A')[:500]}"
            for t in success_trajectories[:3]
        )

        current_yaml = yaml.safe_dump({
            "name": current_skill.name,
            "version": current_skill.version,
            "system_prompt": current_skill.system_prompt,
            "rules": current_skill.rules,
            "examples": current_skill.examples,
        }, allow_unicode=True, default_flow_style=False, sort_keys=False)

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SKILL_GEN_PROMPT.format(
                    max_rules=max_rules,
                    new_version=new_version,
                )},
                {"role": "user", "content": f"""Current Skill (YAML):
```yaml
{current_yaml}
```

Failure Patterns Found:
{patterns_text}

Successful Trajectories (examples of good plans):
{successes_text}

Generate the improved skill YAML:"""}
            ],
        )

        content = get_content(resp)
        # Extract YAML from response (it may be wrapped in ```yaml blocks)
        if "```yaml" in content:
            content = content.split("```yaml")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        data = yaml.safe_load(content)

        return Skill(
            name=data["name"],
            version=data["version"],
            system_prompt=data["system_prompt"].strip() if data["system_prompt"] else "",
            rules=data.get("rules", []),
            examples=data.get("examples", []),
        )

    def save_new_version(self, skill: Skill, output_path: str) -> str:
        save_skill(skill, output_path)
        return output_path

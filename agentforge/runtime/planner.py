from openai import AsyncOpenAI
from agentforge.skill_loader import load_skill
from agentforge.types import PlannerOutput
from agentforge.llm_utils import get_content


class PlannerNode:
    def __init__(self, client: AsyncOpenAI, skill_path: str, model: str = "gpt-4o"):
        self.client = client
        self.skill = load_skill(skill_path)
        self.model = model

    async def __call__(self, state: dict) -> dict:
        task = state["task"]

        rules_text = "\n".join(f"- {r}" for r in self.skill.rules)

        examples_text = ""
        if self.skill.examples:
            examples_text = "\n\n## Examples\n"
            for ex in self.skill.examples:
                examples_text += f"\nTask: {ex['task']}\n"
                examples_text += f"GOOD plan:\n{ex['good_plan']}\n"
                examples_text += f"BAD plan:\n{ex['bad_plan']}\n"

        problem_text = ""
        try:
            with open(task.problem_path, "r") as f:
                problem_text = f.read()
        except FileNotFoundError:
            problem_text = f"Task: {task.slug}"

        messages = [
            {"role": "system", "content": (
                f"{self.skill.system_prompt}\n\n"
                f"## Rules\n{rules_text}"
                f"{examples_text}"
            )},
            {"role": "user", "content": (
                f"## Task\n{problem_text}\n\n"
                f"## Code Directory\n{task.code_dir}\n"
                f"## Test Directory\n{task.tests_dir}\n\n"
                f"Produce a step-by-step plan. Output ONLY the numbered list."
            )}
        ]

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
        )
        plan = get_content(resp)
        token_usage = resp.usage.total_tokens if resp.usage else 0

        state["plan"] = plan
        state["planner_output"] = PlannerOutput(
            skill_version=f"v{self.skill.version}",
            plan=plan,
            token_usage=token_usage,
        )
        return state

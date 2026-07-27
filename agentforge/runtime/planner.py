import re
import logging
from openai import AsyncOpenAI
from agentforge.skill_loader import load_skill
from agentforge.types import PlannerOutput
from agentforge.llm_utils import call_llm, get_content

logger = logging.getLogger("agentforge")

class PlannerNode:
    MAX_VALIDATION_RETRIES = 2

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

        plan = ""
        token_usage = 0
        for attempt in range(self.MAX_VALIDATION_RETRIES + 1):
            resp = await call_llm(self.client, model=self.model, messages=messages)
            plan = get_content(resp)
            token_usage += resp.usage.total_tokens if resp.usage else 0

            errors = self._validate_plan(plan)
            if not errors:
                break

            if attempt < self.MAX_VALIDATION_RETRIES:
                logger.warning(f"Plan validation failed (attempt {attempt+1}): {'; '.join(errors)}")
                messages.append({"role": "assistant", "content": plan})
                messages.append({"role": "user", "content": (
                    f"The plan has these issues:\n"
                    + "\n".join(f"- {e}" for e in errors)
                    + "\n\nPlease fix and output ONLY the corrected numbered list."
                )})

        state["plan"] = plan
        state["planner_output"] = PlannerOutput(
            skill_version=f"v{self.skill.version}",
            plan=plan,
            token_usage=token_usage,
        )
        return state

    def _validate_plan(self, plan: str) -> list[str]:
        """Validate that the plan contains actionable numbered steps. Returns list of errors."""
        errors = []

        if not plan or not plan.strip():
            errors.append("Plan is empty")
            return errors

        lines = [l.strip() for l in plan.split("\n") if l.strip()]
        numbered = [l for l in lines if re.match(r"^\d+[\.\)]\s", l)]

        if not numbered:
            errors.append("No numbered steps found (expected lines like '1. Do X')")
        elif len(numbered) < 2:
            errors.append(f"Only {len(numbered)} numbered step(s) found (need at least 2)")

        # Check for reasonable step descriptions (not too short)
        for i, step in enumerate(numbered):
            text = re.sub(r"^\d+[\.\)]\s*", "", step).strip()
            if len(text) < 10:
                errors.append(f"Step {i+1} is too vague: '{text[:50]}'")

        return errors

import json
import random
from openai import AsyncOpenAI
from agentforge.types import Reflection
from agentforge.llm_utils import get_content

REFLECTION_PROMPT = """You are an agent behavior analyst. Analyze why a Planner's plan
led to task failure.

Output ONLY a JSON object:
{
  "root_cause": "<one sentence explaining why the plan caused failure>",
  "category": "<missing_context | wrong_order | too_vague | over_scoped>",
  "which_rule_violated": null,
  "suggested_fix": "<specific change to the plan or rules that would prevent this>"
}

Categories:
- missing_context: Planner didn't gather enough information before proposing changes
- wrong_order: Steps were in the wrong order
- too_vague: Plan steps were too generic ("fix the bug")
- over_scoped: Plan tried to do too much at once"""

class ReflectionEngine:
    def __init__(self, client: AsyncOpenAI, tasks_dir: str, model: str = "gpt-4o"):
        self.client = client
        self.tasks_dir = tasks_dir
        self.model = model

    async def analyze(self, trajectory: dict) -> Reflection:
        task_id = trajectory["task_id"]
        plan = trajectory.get("planner", {}).get("plan", "")
        coder_steps = trajectory.get("coder_steps", [])
        tester_result = trajectory.get("tester", {}).get("result", "unknown")
        score_total = trajectory.get("score", {}).get("total", 0)

        # Build a concise summary of what happened
        steps_summary = "\n".join(
            f"  Step {s['step']}: {s['tool']}({s['input'][:100]}) -> {s['output_truncated'][:100]}"
            for s in coder_steps
        )

        user_msg = f"""Task ID: {task_id}
Planner's Plan:
{plan}

Coder Execution Steps:
{steps_summary}

Tester Result: {tester_result}
Final Score: {score_total}

Why did this plan fail?"""

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": REFLECTION_PROMPT},
                {"role": "user", "content": user_msg}
            ],
            response_format={"type": "json_object"},
        )

        content = get_content(resp)
        try:
            result = json.loads(content)
        except (json.JSONDecodeError, KeyError):
            return Reflection(
                task_id=task_id,
                root_cause=f"Failed to parse LLM response",
                category="too_vague",
                which_rule_violated=None,
                suggested_fix="Re-run analysis with clearer prompt",
            )

        return Reflection(
            task_id=task_id,
            root_cause=result["root_cause"],
            category=result.get("category", "too_vague"),
            which_rule_violated=result.get("which_rule_violated"),
            suggested_fix=result["suggested_fix"],
        )

    async def analyze_failures(self, trajectories: list[dict], max_samples: int = 15) -> list[Reflection]:
        """Analyze all failed trajectories. Cap at max_samples for cost control."""
        failures = [t for t in trajectories if t.get("score", {}).get("total", 0) < 0.5]

        if len(failures) < 3:
            return []  # Not enough failures to analyze

        if len(failures) > max_samples:
            failures = random.sample(failures, max_samples)

        reflections = []
        for t in failures:
            reflection = await self.analyze(t)
            reflections.append(reflection)

        return reflections

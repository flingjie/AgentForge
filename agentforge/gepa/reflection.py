import json
import logging
from openai import AsyncOpenAI
from agentforge.types import Reflection
from agentforge.llm_utils import call_llm, get_content

logger = logging.getLogger("agentforge")

REFLECTION_PROMPT = """You are an agent behavior analyst. Analyze why a Planner's plan
led to task failure.

Output ONLY a JSON object:
{
  "root_cause": "<one sentence explaining why the plan caused failure>",
  "category": "<missing_context | wrong_order | too_vague | over_scoped | task_defect | verifier_defect | leakage | infrastructure>",
  "which_rule_violated": null,
  "suggested_fix": "<specific change to the plan or rules that would prevent this>"
}

Categories (agent failures — the Planner's plan was the cause):
- missing_context: Planner didn't gather enough information before proposing changes
- wrong_order: Steps were in the wrong order
- too_vague: Plan steps were too generic ("fix the bug")
- over_scoped: Plan tried to do too much at once

Categories (non-agent failures — the plan was fine, the eval itself was broken):
- task_defect: the task's problem.md / eval.yaml / tests are wrong or inconsistent
- verifier_defect: the tests or scoring mis-score, or the reward can be hacked
- leakage: hidden ground truth (e.g. an answer key) was exposed to the agent
- infrastructure: timeout, missing pytest, or the environment failed to start"""

BATCH_CONTEXT_PROMPT = """You are analyzing a batch of agent failure summaries to identify
common themes BEFORE individual analysis.

Review the following failure summaries and identify the 2-3 most common issues.
For each, note the dominant category and a one-line description.

Output ONLY a JSON object:
{
  "common_themes": [
    {"category": "<category>", "description": "<one line>", "count": <int>}
  ],
  "summary": "<one paragraph describing the overall pattern across all failures>"
}"""


def _format_diff_summary(final_diff: dict, max_chars: int = 1500) -> str:
    """Build a size-capped, human/LLM-readable summary of a terminal diff."""
    if not final_diff:
        return ""
    stat = (
        f"changed={len(final_diff.get('changed_files', []))} files, "
        f"+{final_diff.get('additions', 0)}/-{final_diff.get('deletions', 0)}, "
        f"tests_changed={bool(final_diff.get('tests_changed'))}"
    )
    unified = final_diff.get("unified", "")
    truncated = unified[:max_chars]
    if len(unified) > max_chars:
        truncated += f"\n... [diff truncated, {len(unified)} total chars]"
    return f"{stat}\n{truncated}".strip()


class ReflectionEngine:
    def __init__(self, client: AsyncOpenAI, tasks_dir: str, model: str = "gpt-4o",
                 max_samples: int = 15, min_failures: int = 3):
        self.client = client
        self.tasks_dir = tasks_dir
        self.model = model
        self.max_samples = max_samples
        self.min_failures = min_failures

    async def analyze(self, trajectory: dict, batch_context: str = "") -> Reflection:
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

        # Format diff summary (may be empty if no final_diff in trajectory)
        final_diff = trajectory.get("final_diff", {})
        diff_summary = _format_diff_summary(final_diff)

        context_block = ""
        if batch_context:
            context_block = f"Context from analyzing all failures in this batch:\n{batch_context}\n\n"

        user_msg = f"""{context_block}Task ID: {task_id}
Planner's Plan:
{plan}

Coder Execution Steps:
{steps_summary}

Tester Result: {tester_result}
Final Score: {score_total}
Final Diff Summary:
{diff_summary or "(no file changes recorded)"}

Why did this plan fail?"""

        resp = await call_llm(self.client,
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

    def _stratified_sample(self, failures: list[dict]) -> list[dict]:
        """Sample failures with stratification across severity buckets.

        Buckets: severe [0, 0.2), moderate [0.2, 0.5).
        Ensures representation from both severity levels.
        """
        severe = [t for t in failures if t.get("score", {}).get("total", 0) < 0.2]
        moderate = [t for t in failures if 0.2 <= t.get("score", {}).get("total", 0) < 0.5]

        half = self.max_samples // 2
        # Take up to half from severe, remaining from moderate
        sampled = []
        taken_severe = min(len(severe), half)
        sampled.extend(severe[:taken_severe])

        remaining = self.max_samples - len(sampled)
        sampled.extend(moderate[:remaining])

        # Fill remaining slots with any unsampled failures
        if len(sampled) < self.max_samples:
            sampled_ids = {id(t) for t in sampled}
            overflow = [t for t in failures if id(t) not in sampled_ids]
            sampled.extend(overflow[:self.max_samples - len(sampled)])

        return sampled

    async def _build_batch_context(self, failures: list[dict]) -> str:
        """Analyze a batch of failures to identify cross-trajectory themes."""
        summaries = []
        for t in failures[:20]:  # cap for prompt size
            plan = t.get("planner", {}).get("plan", "")[:200]
            score = t.get("score", {}).get("total", 0)
            result = t.get("tester", {}).get("result", "unknown")
            summaries.append(
                f"Task {t['task_id']}: score={score:.2f}, result={result}\n"
                f"  Plan: {plan[:150]}..."
            )

        resp = await call_llm(self.client,
            model=self.model,
            messages=[
                {"role": "system", "content": BATCH_CONTEXT_PROMPT},
                {"role": "user", "content": "Failures:\n\n" + "\n\n".join(summaries)}
            ],
            response_format={"type": "json_object"},
        )

        try:
            result = json.loads(get_content(resp))
            return result.get("summary", "")
        except (json.JSONDecodeError, KeyError):
            return ""

    async def analyze_failures(self, trajectories: list[dict], max_samples: int | None = None) -> list[Reflection]:
        """Analyze all failed trajectories with stratified sampling and batch context.

        Args:
            trajectories: List of trajectory dicts.
            max_samples: Override the configured max_samples if provided.
        """
        failures = [t for t in trajectories if t.get("score", {}).get("total", 0) < 0.5]
        sample_limit = max_samples or self.max_samples

        if len(failures) < self.min_failures:
            logger.info(f"  Only {len(failures)} failures (need ≥{self.min_failures}), skipping reflection")
            return []

        # Stratified sampling
        if len(failures) > sample_limit:
            sampled = self._stratified_sample(failures)
            logger.info(f"  Stratified sampling: {len(sampled)}/{len(failures)} failures "
                         f"(by severity buckets)")
        else:
            sampled = failures

        # Build cross-trajectory context
        batch_context = ""
        if len(sampled) >= 3:
            batch_context = await self._build_batch_context(sampled)
            if batch_context:
                logger.info(f"  Batch context: {batch_context[:100]}...")

        # Individual analysis with batch context
        reflections = []
        for t in sampled:
            reflection = await self.analyze(t, batch_context=batch_context)
            reflections.append(reflection)

        return reflections

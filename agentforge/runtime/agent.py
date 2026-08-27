import time
from collections import Counter

from agentforge.llm_utils import create_async_client
from agentforge.runtime.planner import PlannerNode
from agentforge.runtime.coder import CoderNode
from agentforge.runtime.tester import TesterNode, _format_failure_feedback
from agentforge.config import Config
from agentforge.metrics import LoopMetrics
from agentforge import state as task_state
from agentforge.trajectory.snapshot import snapshot_workspace


class AgentGraph:
    """Sequential agent pipeline: Planner → Coder → Tester.

    Runs a single task through the three nodes and returns the full state dict.
    Includes self-correction: if tests fail, feeds output back to Coder for up
    to MAX_SELF_CORRECT_RETRIES additional fix attempts.
    Persists failure context per task to inform future Planner runs.
    Collects per-run LoopMetrics for observability.
    Recording is handled externally by the caller (CLI or GEPA pipeline).
    """

    MAX_SELF_CORRECT_RETRIES = 2

    def __init__(self, config: Config, planner_skill_path: str):
        self.config = config
        agent_client = create_async_client(config.openai_api_key, config.openai_base_url)
        self.planner = PlannerNode(agent_client, planner_skill_path, model=config.agent_model)
        self.coder = CoderNode(
            agent_client, "skills/coder.yaml", model=config.agent_model,
            max_turns=config.max_coder_turns, max_tokens=config.coder_max_tokens,
        )
        self.tester = TesterNode()

    async def run(self, task, dry_run: bool = False) -> dict:
        metrics = LoopMetrics()
        state: dict = {"task": task}
        state["snapshot_before"] = snapshot_workspace(task.code_dir, task.tests_dir)

        # Inject previous failure context into planner
        failure_hint = task_state.failure_context(task.slug)
        if failure_hint:
            state["failure_hint"] = failure_hint

        # Step 1: Plan (always)
        t0 = time.monotonic()
        state = await self.planner(state)
        metrics.planner_ms = (time.monotonic() - t0) * 1000
        metrics.planner_token_usage = (
            state.get("planner_output").token_usage
            if state.get("planner_output") else 0
        )
        rc = state.get("rule_coverage", {})
        metrics.rule_coverage_pct = rc.get("coverage_pct", 0.0)

        if dry_run:
            state["snapshot_after"] = dict(state["snapshot_before"])
            state["metrics"] = metrics
            return state

        # Step 2: Code
        t0 = time.monotonic()
        state = await self.coder(state)
        metrics.coder_ms = (time.monotonic() - t0) * 1000
        metrics.coder_token_usage = state.get("coder_token_usage", 0)

        # Collect tool usage from coder steps
        coder_steps = state.get("coder_steps", [])
        metrics.coder_turns = len(coder_steps)
        tool_counter = Counter(s.step for s in coder_steps)
        # Map step index → tool name for actual tool counts
        metrics.tools_called = dict(
            Counter(s.tool for s in coder_steps)
        )

        # Step 3: Test + self-correction loop
        t0 = time.monotonic()
        state = await self.tester(state)
        metrics.tester_ms = (time.monotonic() - t0) * 1000

        total_retries = 0
        retry_success = False
        for attempt in range(self.MAX_SELF_CORRECT_RETRIES):
            tester_output = state.get("tester_output")
            if tester_output and tester_output.result == "pass":
                retry_success = total_retries > 0 or (
                    attempt == 0 and tester_output.result == "pass"
                )
                break

            total_retries += 1
            feedback = _format_failure_feedback(tester_output.stdout)

            t0 = time.monotonic()
            state = await self.coder(state, feedback=feedback)
            metrics.coder_ms += (time.monotonic() - t0) * 1000
            metrics.coder_token_usage += state.get("coder_token_usage", 0) - metrics.coder_token_usage

            t0 = time.monotonic()
            state = await self.tester(state)
            metrics.tester_ms += (time.monotonic() - t0) * 1000

            # Update tool counts from retry steps
            retry_steps = state.get("coder_steps", [])[len(coder_steps):]
            for s in retry_steps:
                metrics.tools_called[s.tool] = metrics.tools_called.get(s.tool, 0) + 1
            coder_steps = state.get("coder_steps", [])
            metrics.coder_turns = len(coder_steps)

        metrics.total_retries = total_retries
        # Check if final retry succeeded
        final_output = state.get("tester_output")
        if final_output and final_output.result == "pass" and total_retries > 0:
            metrics.retry_success = True

        # Persist failure context for future runs
        tester_output = state.get("tester_output")
        if tester_output and tester_output.result == "fail":
            metrics.task_passed = False
            task_state.save_failure(task.slug, tester_output.stdout[:500])
        else:
            metrics.task_passed = True
            task_state.record_run(task.slug, passed=True)

        state["metrics"] = metrics
        state["snapshot_after"] = snapshot_workspace(task.code_dir, task.tests_dir)
        return state

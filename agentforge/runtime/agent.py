from agentforge.llm_utils import create_async_client
from agentforge.runtime.planner import PlannerNode
from agentforge.runtime.coder import CoderNode
from agentforge.runtime.tester import TesterNode
from agentforge.config import Config
from agentforge import state as task_state


class AgentGraph:
    """Sequential agent pipeline: Planner → Coder → Tester.

    Runs a single task through the three nodes and returns the full state dict.
    Includes self-correction: if tests fail, feeds output back to Coder for up
    to MAX_SELF_CORRECT_RETRIES additional fix attempts.
    Persists failure context per task to inform future Planner runs.
    Recording is handled externally by the caller (CLI or GEPA pipeline).
    """

    MAX_SELF_CORRECT_RETRIES = 2

    def __init__(self, config: Config, planner_skill_path: str):
        self.config = config
        agent_client = create_async_client(config.openai_api_key, config.openai_base_url)
        self.planner = PlannerNode(agent_client, planner_skill_path, model=config.agent_model)
        self.coder = CoderNode(agent_client, "skills/coder.yaml", model=config.agent_model)
        self.tester = TesterNode()

    async def run(self, task, dry_run: bool = False) -> dict:
        state: dict = {"task": task}

        # Inject previous failure context into planner
        failure_hint = task_state.failure_context(task.slug)
        if failure_hint:
            state["failure_hint"] = failure_hint

        # Step 1: Plan (always)
        state = await self.planner(state)

        if dry_run:
            return state

        # Step 2: Code
        state = await self.coder(state)

        # Step 3: Test + self-correction loop
        state = await self.tester(state)

        for attempt in range(self.MAX_SELF_CORRECT_RETRIES):
            tester_output = state.get("tester_output")
            if tester_output and tester_output.result == "pass":
                break

            feedback = (
                f"Tests failed. Here is the test output:\n\n"
                f"```\n{tester_output.stdout[:1500]}\n```\n\n"
                f"Analyze the failures and fix the code. Read the failing test file and "
                f"the implementation, then make targeted changes. Do NOT rewrite everything."
            )
            state = await self.coder(state, feedback=feedback)
            state = await self.tester(state)

        # Persist failure context for future runs
        tester_output = state.get("tester_output")
        if tester_output and tester_output.result == "fail":
            task_state.save_failure(task.slug, tester_output.stdout[:500])
        else:
            task_state.record_run(task.slug, passed=True)

        return state

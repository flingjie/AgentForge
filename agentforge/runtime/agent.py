from agentforge.llm_utils import create_async_client
from agentforge.runtime.planner import PlannerNode
from agentforge.runtime.coder import CoderNode
from agentforge.runtime.tester import TesterNode
from agentforge.config import Config


class AgentGraph:
    """Sequential agent pipeline: Planner → Coder → Tester.

    Runs a single task through the three nodes and returns the full state dict.
    Includes self-correction: if tests fail, feeds output back to Coder for up
    to MAX_SELF_CORRECT_RETRIES additional fix attempts.
    Recording is handled externally by the caller (CLI or GEPA pipeline).
    """

    MAX_SELF_CORRECT_RETRIES = 2

    def __init__(self, config: Config, planner_skill_path: str):
        self.config = config
        agent_client = create_async_client(config.openai_api_key, config.openai_base_url)
        self.planner = PlannerNode(agent_client, planner_skill_path, model=config.agent_model)
        self.coder = CoderNode(agent_client, "skills/coder.yaml", model=config.agent_model)
        self.tester = TesterNode()

    async def run(self, task) -> dict:
        state: dict = {"task": task}

        # Step 1: Plan
        state = await self.planner(state)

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

        return state

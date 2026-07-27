from openai import AsyncOpenAI
from agentforge.runtime.planner import PlannerNode
from agentforge.runtime.coder import CoderNode
from agentforge.runtime.tester import TesterNode
from agentforge.config import Config


class AgentGraph:
    """Sequential agent pipeline: Planner → Coder → Tester.

    Runs a single task through the three nodes and returns the full state dict.
    Recording is handled externally by the caller (CLI or GEPA pipeline).
    """

    def __init__(self, config: Config, planner_skill_path: str):
        self.config = config
        kwargs = {"api_key": config.openai_api_key}
        if config.openai_base_url:
            kwargs["base_url"] = config.openai_base_url
        agent_client = AsyncOpenAI(**kwargs)
        self.planner = PlannerNode(agent_client, planner_skill_path, model=config.agent_model)
        self.coder = CoderNode(agent_client, "skills/coder.yaml", model=config.agent_model)
        self.tester = TesterNode()

    async def run(self, task) -> dict:
        state = {"task": task}

        # Step 1: Plan
        state = await self.planner(state)

        # Step 2: Code
        state = await self.coder(state)

        # Step 3: Test
        state = await self.tester(state)

        return state

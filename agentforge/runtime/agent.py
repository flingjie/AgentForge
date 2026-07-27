from openai import AsyncOpenAI
from agentforge.runtime.planner import PlannerNode
from agentforge.runtime.coder import CoderNode
from agentforge.runtime.tester import TesterNode
from agentforge.config import Config


class AgentGraph:
    def __init__(self, config: Config, planner_skill_path: str):
        self.config = config
        agent_client = AsyncOpenAI(api_key=config.openai_api_key)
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
